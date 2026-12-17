"""Audit gate: python -m zeroleak.audit train.jsonl [--test data/test/*.jsonl] [--out clean.jsonl]
Drops bad rows and prints drop counts per reason (they go into the model card)."""
import argparse
import json
import re
from collections import Counter

from .taxonomy import TYPES

_ID_LIKE = re.compile(r"(?<![\w@.-])(?=[A-Za-z0-9@._-]*\d)[A-Za-z0-9@._-]{6,}")  # tokens with a digit: IDs, keys, phones


def _shingles(text: str, n: int = 12) -> set[str]:
    w = text.lower().split()
    return {" ".join(w[i:i + n]) for i in range(max(0, len(w) - n + 1))}


def check_row(row: dict, test_shingles: set, test_ids: set) -> str | None:
    """Reason the row fails, or None if it passes."""
    text, spans = row.get("text"), row.get("spans")
    if not isinstance(text, str) or not isinstance(spans, list):
        return "bad_schema"
    if any(not isinstance(s, dict) or s.get("type") not in TYPES or not isinstance(s.get("text"), str) for s in spans):
        return "bad_type"
    if any(s["text"] not in text for s in spans):
        return "span_not_in_text"
    if row.get("domain") == "clean" and spans:
        return "clean_row_has_spans"
    if _shingles(text) & test_shingles or set(_ID_LIKE.findall(text)) & test_ids:
        return "test_leakage"
    return None


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("train")
    ap.add_argument("--test", nargs="*", default=[])
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    test_shingles, test_ids = set(), set()
    for path in a.test:
        for line in open(path, encoding="utf-8"):
            t = json.loads(line)["text"]
            test_shingles |= _shingles(t)
            test_ids |= set(_ID_LIKE.findall(t))
    reasons, kept = Counter(), []
    for line in open(a.train, encoding="utf-8"):
        row = json.loads(line)
        r = check_row(row, test_shingles, test_ids)
        reasons[r or "ok"] += 1
        if r is None:
            kept.append(row)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in kept)
    print(json.dumps(dict(reasons), indent=2))


if __name__ == "__main__":
    main()
