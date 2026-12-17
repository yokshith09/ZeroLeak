"""Convert generator rows to Adaption upload files (and back).

    python -m zeroleak.prep pc    data/train/seed.jsonl --out data/train/seed_pc.jsonl     # raw, train-ready
    python -m zeroleak.prep adapt data/train/seed.jsonl --out data/train/seed_adapt.jsonl  # input for Adaptive Data
The prompt is always rebuilt with model.build_prompt, so training and inference see the same format.
"""
import argparse
import json

from .model import build_prompt


def completion(spans: list[dict]) -> str:
    return json.dumps({"spans": [{"text": s["text"], "type": s["type"]} for s in spans]}, ensure_ascii=False)


def to_pc(row: dict) -> dict:
    return {"prompt": build_prompt(row["text"]), "completion": completion(row["spans"])}


def to_adapt(row: dict) -> dict:
    # short columns so Adaptive Data works on the text itself; the instruction is re-added after download
    return {"text": row["text"], "completion": completion(row["spans"]), "domain": row["domain"]}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["pc", "adapt"])
    ap.add_argument("src")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    fn = to_pc if a.kind == "pc" else to_adapt
    rows = [fn(json.loads(l)) for l in open(a.src, encoding="utf-8")]
    with open(a.out, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(f"wrote {len(rows)} rows -> {a.out}")


if __name__ == "__main__":
    main()
