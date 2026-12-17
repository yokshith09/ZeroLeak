"""Convert hand-written cases (inline markup) into the frozen test format.

    python scripts/import_handwritten.py data/handwritten/cases.txt            # check only
    python scripts/import_handwritten.py data/handwritten/cases.txt --write    # freeze to data/test/

Format (see data/handwritten/TEMPLATE.md): cases separated by a line '---'; optional first line
'# domain: chat'; mark each private value as [[value|TYPE]]. A case with no markup is a clean case.
"""
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from zeroleak.taxonomy import TYPES  # noqa: E402

MARK = re.compile(r"\[\[(.+?)\|([A-Z_]+)\]\]")
OUT = Path("data/test/test_handwritten.jsonl")


def parse(raw: str) -> list[dict]:
    rows, errors = [], []
    for i, block in enumerate(b.strip() for b in re.split(r"^---\s*$", raw, flags=re.M)):
        if not block:
            continue
        domain = "handwritten"
        if block.startswith("# domain:"):
            first, _, block = block.partition("\n")
            domain = first.split(":", 1)[1].strip() or domain
        bad = [t for _, t in MARK.findall(block) if t not in TYPES]
        if bad:
            errors.append(f"case {i + 1}: unknown type(s) {bad}; use one of {sorted(TYPES)}")
        spans, seen = [], set()
        for v, t in MARK.findall(block):
            if (v, t) not in seen:
                seen.add((v, t))
                spans.append({"text": v, "type": t})
        text = MARK.sub(lambda m: m.group(1), block)
        if "[[" in text or "]]" in text:
            errors.append(f"case {i + 1}: broken markup, check [[value|TYPE]]")
        rows.append({"id": f"hw-{len(rows):03d}", "domain": domain, "text": text, "spans": spans})
    if errors:
        raise SystemExit("\n".join(errors))
    return rows


def main() -> None:
    src = Path(sys.argv[1])
    rows = parse(src.read_text(encoding="utf-8"))
    types = Counter(s["type"] for r in rows for s in r["spans"])
    print(f"{len(rows)} cases | clean (no markup): {sum(not r['spans'] for r in rows)} | spans by type: {dict(types)}")
    if "--write" in sys.argv:
        if OUT.exists():
            raise SystemExit(f"{OUT} exists and is frozen; make a new version instead of overwriting")
        data = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
        OUT.write_text(data, encoding="utf-8")
        print(f"frozen -> {OUT}  sha256 {hashlib.sha256(data.encode()).hexdigest()[:16].upper()}  (add to MANIFEST.md)")


if __name__ == "__main__":
    main()
