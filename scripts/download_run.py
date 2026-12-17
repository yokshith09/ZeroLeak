"""Download an AutoScientist run's trained artifact.  Needs ADAPTION_API_KEY in the environment.
    python scripts/download_run.py <experiment_id> runs/run1
"""
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

from adaption import Adaption

run_id, out = sys.argv[1], Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
archive = out / "artifact.bin"
with Adaption().autoscientist.with_streaming_response.download(run_id) as resp:
    resp.stream_to_file(archive)
print("downloaded", archive.stat().st_size // 1024, "KB")
if archive.read_bytes()[:4] == b"\x28\xb5\x2f\xfd":  # zstd tar (what AutoScientist returns)
    # bsdtar (Windows/macOS tar) reads zstd and refuses absolute and '..' paths by default
    subprocess.run(["tar", "-xf", str(archive), "-C", str(out)], check=True)
elif tarfile.is_tarfile(archive):
    with tarfile.open(archive) as t:
        t.extractall(out, filter="data")  # filter blocks path traversal
elif zipfile.is_zipfile(archive):
    with zipfile.ZipFile(archive) as z:
        for n in z.namelist():  # refuse absolute / parent paths
            if n.startswith(("/", "\\")) or ".." in Path(n).parts:
                raise SystemExit(f"unsafe path in archive: {n}")
        z.extractall(out)
for p in sorted(out.rglob("*")):
    if p.is_file() and p != archive:
        print(f"{p.relative_to(out)}  {p.stat().st_size // 1024} KB")
