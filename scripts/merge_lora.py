"""Merge a PEFT LoRA adapter into base safetensors: W += (alpha/r) * B @ A. No peft needed.

    python scripts/merge_lora.py models/Qwen3.5-2B-hf runs/run3 models/zeroleak-run3-merged
Copies the base config/tokenizer files; writes one merged model.safetensors.
"""
import json
import shutil
import sys
from pathlib import Path

import torch
from safetensors import safe_open
from safetensors.torch import save_file

base_dir, lora_dir, out_dir = map(Path, sys.argv[1:4])
cfg = json.loads((lora_dir / "adapter_config.json").read_text(encoding="utf-8-sig"))
assert not cfg.get("use_rslora") and not cfg.get("use_dora"), "only plain LoRA is supported"
scale = cfg["lora_alpha"] / cfg["r"]

lora = safe_open(lora_dir / "adapter_model.safetensors", "pt")
pairs = {k[len("base_model.model."):-len(".lora_A.weight")] + ".weight": k for k in lora.keys() if k.endswith("lora_A.weight")}

(base_file,) = base_dir.glob("model*.safetensors")
merged, done = {}, 0
with safe_open(base_file, "pt") as f:
    meta = f.metadata()
    for k in f.keys():
        w = f.get_tensor(k)
        if k in pairs:
            a = lora.get_tensor(pairs[k]).float()
            b = lora.get_tensor(pairs[k].replace("lora_A", "lora_B")).float()
            w = (w.float() + scale * (b @ a)).to(w.dtype)
            done += 1
        merged[k] = w
assert done == len(pairs), f"merged {done} of {len(pairs)} LoRA pairs; key names did not match"

out_dir.mkdir(parents=True, exist_ok=True)
save_file(merged, out_dir / "model.safetensors", metadata=meta or {"format": "pt"})
for p in base_dir.iterdir():
    if p.is_file() and p.suffix != ".safetensors" and p.name != "model.safetensors.index.json":
        shutil.copy2(p, out_dir / p.name)
print(f"merged {done} layers (scale {scale}) -> {out_dir}")
