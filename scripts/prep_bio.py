"""Convert ZeroLeak span JSONL rows to non-overlapping character spans and BIO token labels.

    python scripts/prep_bio.py --in data/train/run3_rows_audited.jsonl --out data/train/bio_run3.jsonl
    python scripts/prep_bio.py --self-check

Reuses zeroleak.align (locate, merge) and zeroleak.taxonomy (TYPES).
Note: data/train/*.jsonl is git-ignored; never pass data/test/ to training.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from zeroleak.align import locate, merge  # noqa: E402
from zeroleak.taxonomy import TYPES, Span  # noqa: E402

LABEL_LIST = ["O"] + [f"{pfx}-{typ}" for typ in sorted(TYPES) for pfx in ("B", "I")]
LABEL2ID = {lbl: i for i, lbl in enumerate(LABEL_LIST)}
ID2LABEL = {i: lbl for i, lbl in enumerate(LABEL_LIST)}


def gold_char_spans(text: str, raw_spans: list[dict]) -> tuple[list[Span], int]:
    """Locate gold span strings in text and resolve overlaps with zeroleak.align.merge()."""
    found: list[Span] = []
    missed = 0
    for item in raw_spans:
        needle = item.get("text", "")
        typ = item.get("type", "")
        if typ not in TYPES or not needle:
            continue
        hits = locate(text, needle)
        if not hits:
            missed += 1
            continue
        for s, e in hits:
            found.append(Span(s, e, typ, "regex"))  # "regex" source keeps priority stable in merge()
    return merge(found), missed


def align_offsets_to_bio(offsets: list[tuple[int, int]], spans: list[Span]) -> list[int]:
    """Map tokenizer (char_start, char_end) offsets to BIO label IDs (-100 for special tokens)."""
    labels: list[int] = []
    active_span_idx = -1
    for start, end in offsets:
        if start == end:  # special / padding tokens
            labels.append(-100)
            continue
        matched_idx = -1
        for i, sp in enumerate(spans):
            if start < sp.end and end > sp.start:
                matched_idx = i
                break
        if matched_idx == -1:
            labels.append(LABEL2ID["O"])
            active_span_idx = -1
        else:
            typ = spans[matched_idx].type
            prefix = "I" if matched_idx == active_span_idx else "B"
            labels.append(LABEL2ID[f"{prefix}-{typ}"])
            active_span_idx = matched_idx
    return labels


def bio_to_spans(text: str, offsets: list[tuple[int, int]], pred_ids: list[int]) -> list[dict]:
    """Decode predicted BIO tag IDs + char offsets back to [{"text": ..., "type": ...}]."""
    out: list[dict] = []
    cur_type: str | None = None
    cur_start, cur_end = -1, -1

    def flush() -> None:
        nonlocal cur_type, cur_start, cur_end
        if cur_type is not None and cur_start >= 0 and cur_end > cur_start:
            snippet = text[cur_start:cur_end].strip()
            if snippet:
                out.append({"text": snippet, "type": cur_type})
        cur_type, cur_start, cur_end = None, -1, -1

    for (start, end), lid in zip(offsets, pred_ids):
        if start == end or lid < 0 or lid >= len(LABEL_LIST):
            flush()
            continue
        tag = ID2LABEL[lid]
        if tag == "O":
            flush()
            continue
        prefix, typ = tag.split("-", 1)
        if prefix == "B" or cur_type != typ:
            flush()
            cur_type, cur_start, cur_end = typ, start, end
        else:
            cur_end = end
    flush()
    return out


def _self_check() -> None:
    text = "Hi, Priya Nair sent PAN ABCDE1234F."
    raw = [{"text": "Priya Nair", "type": "PERSON"}, {"text": "ABCDE1234F", "type": "GOV_ID"}]
    spans, missed = gold_char_spans(text, raw)
    assert missed == 0 and len(spans) == 2
    # Mock subword offsets including CLS/SEP (0, 0)
    offsets = [(0, 0), (0, 2), (2, 3), (4, 9), (10, 14), (15, 19), (20, 23), (24, 29), (29, 34), (34, 35), (0, 0)]
    labels = align_offsets_to_bio(offsets, spans)
    assert labels[0] == -100 and labels[-1] == -100
    assert ID2LABEL[labels[3]] == "B-PERSON" and ID2LABEL[labels[4]] == "I-PERSON"
    assert ID2LABEL[labels[7]] == "B-GOV_ID" and ID2LABEL[labels[8]] == "I-GOV_ID"
    decoded = bio_to_spans(text, offsets, labels)
    assert decoded == [{"text": "Priya Nair", "type": "PERSON"}, {"text": "ABCDE1234F", "type": "GOV_ID"}], decoded
    print(f"prep_bio self-check OK ({len(LABEL_LIST)} labels)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", default="data/train/run3_rows_audited.jsonl")
    ap.add_argument("--out", default="data/train/bio_run3.jsonl")
    ap.add_argument("--self-check", action="store_true")
    a = ap.parse_args()
    if a.self_check:
        _self_check()
        return

    src = Path(a.src)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    counts: Counter[str] = Counter()
    total_rows, total_missed = 0, 0
    with src.open(encoding="utf-8") as fin, out.open("w", encoding="utf-8") as fout:
        for line in fin:
            if not line.strip():
                continue
            row = json.loads(line)
            spans, missed = gold_char_spans(row["text"], row.get("spans", []))
            total_rows += 1
            total_missed += missed
            for sp in spans:
                counts[sp.type] += 1
            fout.write(json.dumps({
                "id": row.get("id", f"row-{total_rows}"),
                "text": row["text"],
                "spans": [{"start": sp.start, "end": sp.end, "type": sp.type} for sp in spans],
            }, ensure_ascii=False) + "\n")
    print(f"Converted {total_rows} rows -> {out} ({sum(counts.values())} spans, {total_missed} unlocated)")
    for typ in sorted(TYPES):
        print(f"  {typ:<16} {counts[typ]}")


if __name__ == "__main__":
    main()
