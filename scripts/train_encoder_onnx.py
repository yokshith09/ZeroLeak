"""Fine-tune a ~278M multilingual encoder (XLM-RoBERTa / IndicBERTv2 / mDeBERTa-v3) for ZeroLeak BIO tagging,
export to FP32 ONNX, and dynamically quantize to INT8 ONNX (~270-290 MB).

    # Run on a GPU machine (Colab / Kaggle T4 recommended; ~15-20 min for 4 epochs):
    python scripts/train_encoder_onnx.py --model xlm-roberta-base --train data/train/run3_rows_audited.jsonl --out models/zeroleak-xlmr-int8

    # Drop-in inference callable once onnxruntime is installed:
    from scripts.train_encoder_onnx import OnnxSpanModel
    model = OnnxSpanModel("models/zeroleak-xlmr-int8/model_int8.onnx", "models/zeroleak-xlmr-int8")
    # Pass `model` directly into zeroleak.pipeline.protect(text, "BALANCED", model)

Minimal deps: torch, transformers for training; onnx + onnxruntime for export/quantization/inference.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.prep_bio import ID2LABEL, LABEL2ID, LABEL_LIST, align_offsets_to_bio, bio_to_spans, gold_char_spans  # noqa: E402


def encode_rows(path: Path, tokenizer, max_length: int = 384) -> list[dict]:
    items = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            row = json.loads(line)
            spans, _ = gold_char_spans(row["text"], row.get("spans", []))
            enc = tokenizer(
                row["text"],
                return_offsets_mapping=True,
                truncation=True,
                max_length=max_length,
            )
            labels = align_offsets_to_bio(enc["offset_mapping"], spans)
            items.append({
                "input_ids": enc["input_ids"],
                "attention_mask": enc["attention_mask"],
                "labels": labels,
            })
    return items


def export_int8_onnx(model, tokenizer, out_dir: Path, max_length: int = 384) -> Path:
    import torch
    from onnxruntime.quantization import QuantType, quantize_dynamic

    model.eval().cpu()
    fp32_path = out_dir / "model_fp32.onnx"
    int8_path = out_dir / "model_int8.onnx"
    dummy = tokenizer("ZeroLeak export check", return_tensors="pt", truncation=True, max_length=max_length)
    torch.onnx.export(
        model,
        (dummy["input_ids"], dummy["attention_mask"]),
        str(fp32_path),
        input_names=["input_ids", "attention_mask"],
        output_names=["logits"],
        dynamic_axes={
            "input_ids": {0: "batch", 1: "seq"},
            "attention_mask": {0: "batch", 1: "seq"},
            "logits": {0: "batch", 1: "seq"},
        },
        opset_version=17,
    )
    quantize_dynamic(str(fp32_path), str(int8_path), weight_type=QuantType.QUInt8)
    print(f"Exported FP32 ({fp32_path.stat().st_size / 1e6:.1f} MB) -> INT8 ({int8_path.stat().st_size / 1e6:.1f} MB): {int8_path}")
    return int8_path


class OnnxSpanModel:
    """Drop-in replacement for LlamaServerModel: callable(chunk) -> [{"text", "type"}]."""

    def __init__(self, onnx_path: str | Path, tokenizer_dir: str | Path, max_length: int = 384):
        import onnxruntime as ort
        from transformers import AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(str(tokenizer_dir), use_fast=True)
        self.session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
        self.max_length = max_length

    def __call__(self, chunk: str) -> list[dict]:
        import numpy as np

        enc = self.tokenizer(
            chunk,
            return_offsets_mapping=True,
            return_tensors="np",
            truncation=True,
            max_length=self.max_length,
        )
        logits = self.session.run(
            ["logits"],
            {
                "input_ids": enc["input_ids"].astype(np.int64),
                "attention_mask": enc["attention_mask"].astype(np.int64),
            },
        )[0][0]
        pred_ids = logits.argmax(axis=-1).tolist()
        offsets = [(int(s), int(e)) for s, e in enc["offset_mapping"][0]]
        return bio_to_spans(chunk, offsets, pred_ids)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="xlm-roberta-base",
                    help="e.g. xlm-roberta-base, ai4bharat/IndicBERTv2-MLM-Sam-TLM, microsoft/mdeberta-v3-base")
    ap.add_argument("--train", default="data/train/run3_rows_audited.jsonl")
    ap.add_argument("--out", default="models/zeroleak-xlmr-int8")
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--batch-size", type=int, default=16)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--max-length", type=int, default=384)
    a = ap.parse_args()

    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoModelForTokenClassification, AutoTokenizer, get_linear_schedule_with_warmup

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Training {a.model} on {device} (epochs={a.epochs}, bs={a.batch_size}, lr={a.lr})")
    tokenizer = AutoTokenizer.from_pretrained(a.model, use_fast=True)
    train_items = encode_rows(Path(a.train), tokenizer, a.max_length)
    print(f"Encoded {len(train_items)} training rows.")

    pad_id = tokenizer.pad_token_id if tokenizer.pad_token_id is not None else 0

    def collate(batch: list[dict]) -> dict[str, torch.Tensor]:
        max_len = max(len(x["input_ids"]) for x in batch)
        return {
            "input_ids": torch.tensor([x["input_ids"] + [pad_id] * (max_len - len(x["input_ids"])) for x in batch], dtype=torch.long),
            "attention_mask": torch.tensor([x["attention_mask"] + [0] * (max_len - len(x["attention_mask"])) for x in batch], dtype=torch.long),
            "labels": torch.tensor([x["labels"] + [-100] * (max_len - len(x["labels"])) for x in batch], dtype=torch.long),
        }

    loader = DataLoader(train_items, batch_size=a.batch_size, shuffle=True, collate_fn=collate)
    model = AutoModelForTokenClassification.from_pretrained(
        a.model, num_labels=len(LABEL_LIST), id2label=ID2LABEL, label2id=LABEL2ID
    ).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01)
    total_steps = len(loader) * a.epochs
    sched = get_linear_schedule_with_warmup(opt, int(0.1 * total_steps), total_steps)

    model.train()
    for ep in range(1, a.epochs + 1):
        loss_sum = 0.0
        for batch in loader:
            batch = {k: v.to(device) for k, v in batch.items()}
            loss = model(**batch).loss
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            sched.step()
            opt.zero_grad()
            loss_sum += loss.item()
        print(f"Epoch {ep}/{a.epochs}: avg_loss={loss_sum / max(1, len(loader)):.4f}", flush=True)

    out_dir = Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)
    try:
        export_int8_onnx(model, tokenizer, out_dir, a.max_length)
    except ImportError as e:
        print(f"Saved PyTorch checkpoint to {out_dir}. Install onnx + onnxruntime to export INT8 ONNX ({e}).")


if __name__ == "__main__":
    main()
