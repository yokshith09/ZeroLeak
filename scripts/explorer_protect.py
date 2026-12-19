"""Stage C client: mask a plain-text file via the local ZeroLeak service.

Writes `<stem>.masked<suffix>` beside the source file (leaves original untouched).
Falls back to direct local `protect()` in regex-only mode ONLY with an explicit warning if the service is unreachable.

    python scripts/explorer_protect.py path\\to\\notes.txt --mode BALANCED
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from zeroleak.service import DEFAULT_PORT, PORT_FILE, TOKEN_FILE  # noqa: E402

SUPPORTED_EXTS = {".txt", ".log", ".md", ".env", ".csv", ".json", ".yaml", ".yml"}


def notify(title: str, body: str, warn: bool = False) -> None:
    if os.name == "nt":
        try:
            flags = 0x30 if warn else 0x40  # MB_ICONWARNING / MB_ICONINFORMATION
            ctypes.windll.user32.MessageBoxW(0, body, title, flags)
            return
        except Exception:
            pass
    print(f"[{title}] {body}", file=sys.stderr if warn else sys.stdout)


def masked_output_path(src: Path) -> Path:
    return src.with_name(f"{src.stem}.masked{src.suffix}")


def call_service(text: str, mode: str) -> dict:
    port = int(PORT_FILE.read_text(encoding="utf-8").strip()) if PORT_FILE.exists() else DEFAULT_PORT
    token = TOKEN_FILE.read_text(encoding="utf-8").strip() if TOKEN_FILE.exists() else ""
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/v1/protect",
        data=json.dumps({"text": text, "mode": mode, "surface": "explorer"}).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read().decode("utf-8"))


def protect_file(src: Path, mode: str = "BALANCED", allow_fallback: bool = True) -> tuple[Path, dict]:
    if not src.exists() or not src.is_file():
        raise FileNotFoundError(f"File not found: {src}")
    if src.suffix.lower() not in SUPPORTED_EXTS and src.name.lower() != ".env":
        raise ValueError(f"Unsupported file type '{src.suffix}'. Supported: {sorted(SUPPORTED_EXTS)}")
    text = src.read_text(encoding="utf-8", errors="replace")
    try:
        resp = call_service(text, mode)
    except Exception as exc:
        if not allow_fallback:
            raise
        from zeroleak.pipeline import protect

        res = protect(text, mode, None)
        resp = {
            "masked": res.masked,
            "protection_level": "regex_only",
            "report": {**res.report, "warnings": res.report.get("warnings", []) + [f"service unreachable ({type(exc).__name__})"]},
        }
    out = masked_output_path(src)
    out.write_text(resp["masked"], encoding="utf-8")
    return out, resp


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
    ap.add_argument("--mode", default="BALANCED", choices=["STRICT", "BALANCED", "DEVELOPER"])
    ap.add_argument("--quiet", action="store_true", help="skip Windows popup dialog")
    a = ap.parse_args(argv)
    try:
        out, resp = protect_file(a.file, a.mode)
    except Exception as exc:
        if not a.quiet:
            notify("ZeroLeak Error", str(exc), warn=True)
        else:
            print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    level = resp.get("protection_level", "regex_only")
    masked_n = resp.get("report", {}).get("masked", 0)
    is_warn = level != "full"
    msg = (
        f"Saved masked copy:\n{out}\n\n"
        f"Masked items: {masked_n}\n"
        f"Protection: {'FULL (Local AI + Rules)' if not is_warn else 'REDUCED (Rules only — names may be missed)'}"
    )
    if not a.quiet:
        notify("ZeroLeak", msg, warn=is_warn)
    else:
        print(msg)


if __name__ == "__main__":
    main()
