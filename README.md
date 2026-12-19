<p align="center">
  <img src="docs/assets/zeroleak-hero.svg" alt="ZeroLeak — Offline privacy firewall for cloud AI" width="100%" />
</p>

<p align="center">
  <a href="https://huggingface.co/YOKSHITH/zeroleak"><img src="https://img.shields.io/badge/Hugging%20Face-YOKSHITH%2Fzeroleak-ffd21e?logo=huggingface&logoColor=000" alt="Hugging Face"></a>
  <a href="https://www.kaggle.com/models/yokshithkuchipudi/zeroleak"><img src="https://img.shields.io/badge/Kaggle-zeroleak-20beff?logo=kaggle&logoColor=fff" alt="Kaggle"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-0f766e" alt="Apache-2.0 License"></a>
  <img src="https://img.shields.io/badge/Tests-69%20passing-14b8a6" alt="69 tests passing">
  <img src="https://img.shields.io/badge/Privacy-100%25%20Local-0f172a" alt="100% Local">
</p>

<p align="center">
  <strong>ZeroLeak</strong> detects personal data and secrets on your own laptop, replaces them with reversible placeholders (<code>«PERSON_1»</code>) <em>before</em> anything leaves your PC, and restores the real values in the cloud AI's reply.
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> •
  <a href="#system-architecture">System Architecture</a> •
  <a href="#model-architecture">Model Architecture</a> •
  <a href="#benchmarks">Benchmarks</a> •
  <a href="MODEL_CARD.md">Model Card</a> •
  <a href="results/CHANGELOG.md">Changelog</a>
</p>

---

## Why ZeroLeak?

People paste confidential text into cloud AI tools every day — contracts, payslips, `.env` files, server logs, customer emails, Aadhaar/PAN numbers. Once sent, the leak has already happened, and **cloud AI can't be the fix because using it is the leak**.

- **Runs offline on a normal laptop:** no cloud sync, no telemetry, and raw input text is never logged.
- **Defense in depth:** a deterministic regex/checksum scanner and a fine-tuned local model run **independently**, then merge behind a Python policy layer — `CRITICAL` rules can never be overridden by prompt injection.
- **Built for everyday users, not just CLI:** ships with a local web UI, Windows Explorer right-click masking, global clipboard hotkeys, and a Chrome / Edge / Brave extension.

Built for the **Adaptive Intelligence Challenge** (`Adaption × HackCulture`) using **Adaption AutoScientist** and **Adaptive Data**.

---

## System Architecture

<p align="center">
  <img src="docs/assets/pipeline-architecture.svg" alt="ZeroLeak System and Pipeline Architecture" width="100%" />
</p>

| Stage | Module | Role |
|---|---|---|
| **Service Layer** | [zeroleak/service.py](zeroleak/service.py) | Loopback-only (`127.0.0.1`) HTTP engine with bearer token auth, strict `Host`/`Origin` checks, per-session isolated `Vault` locks, serialized inference lock, and lazy `llama-server --no-webui` management (Windows Job Object cleanup). |
| **Stage 0 — Chunk** | [zeroleak/model.py](zeroleak/model.py) | Splits long text into ~3,000-char line-bounded chunks with 400-char overlap so boundary spans appear whole. |
| **Stage 1 — Rules** | [zeroleak/scanner.py](zeroleak/scanner.py) | Regex + checksums (PAN, GSTIN, Verhoeff Aadhaar, Luhn cards, IFSC, UPI, API keys, JWTs, PEM keys, DB URIs, private IPs, chat headers). Runs in `<1 ms`, immune to prompt injection. |
| **Stage 2 — Local AI** | [zeroleak/model.py](zeroleak/model.py) | Fine-tuned `Qwen3.5-2B` (LoRA) finds contextual PII regex misses: names, indirect identifiers, addresses, orgs, medical notes, OCR-noisy IDs, and unlabelled accounts. |
| **Stage 3 — Policy** | [zeroleak/filters.py](zeroleak/filters.py), [zeroleak/taxonomy.py](zeroleak/taxonomy.py) | Drops dummy values / env-var names / loopback, verifies every model span against source offsets, and applies `STRICT`, `BALANCED`, or `DEVELOPER` policy in Python. |
| **Stage 4 — Vault** | [zeroleak/vault.py](zeroleak/vault.py) | Offset-based masking (never global `str.replace`), in-RAM placeholder map with 30-min TTL, fuzzy restore, and on-demand shred. |

> **Honest fallback:** If `llama-server` is stopped or unreachable, ZeroLeak falls back to regex-only mode and displays an **explicit warning banner** — it never silently pretends full AI protection is active.

---

## Model Architecture

<p align="center">
  <img src="docs/assets/model-architecture.svg" alt="ZeroLeak Stage 2 Model Architecture — Qwen3.5-2B + LoRA" width="100%" />
</p>

| Component | Detail |
|---|---|
| **Base model** | [`Qwen/Qwen3.5-2B`](https://huggingface.co/Qwen/Qwen3.5-2B) (Apache-2.0) — hybrid linear + full attention |
| **Active layers** | `24` decoder blocks (`18` `linear_attention` + `6` `full_attention`, every 4th layer) |
| **Dimensions** | `hidden_size = 2048` · `intermediate_size = 6144` (SiLU) · `8Q / 2KV` heads (`head_dim = 256`) |
| **Vocabulary** | `248,320` tokens with tied input/output embeddings (`tie_word_embeddings: true`) |
| **Fine-tuning** | LoRA (`r = 16`, `α = 32`, `scale = 2.0`), merged across `96` linear layers, 3 epochs (`lr = 1e-4`) via Adaption AutoScientist |
| **Training data** | `5,000` synthetic rows + `1,390` Hindi/Telugu/Indian-English audited rows from Adaptive Data (zero real personal data) |
| **Decoding** | `temperature = 0`, `enable_thinking = False`, JSON-schema grammar forcing `{"spans":[{"text":...,"type":...}]}` |
| **Compact build (`IQ3_M`)** | 40-chunk training-set `imatrix` + `q4_K` tied embeddings (`397.9 → 272.8 MiB`) + 15 unused `blk.24` NextN/MTP tensors pruned → **`894.9 MiB` (`-29.1%`)** |

### Released Model Builds

| Variant | Size | Best For | Where to Download |
|---|---|---|---|
| **`zeroleak-run3-Q4_K_M.gguf`** | `1.32 GB` (`1,261.7 MiB`) | Standard quality & highest label accuracy (`macro-F1 0.994` synthetic) | [HF](https://huggingface.co/YOKSHITH/zeroleak) · [Kaggle](https://www.kaggle.com/models/yokshithkuchipudi/zeroleak/Gguf/run3-q4_k_m-gguf) |
| **`zeroleak-run3-IQ3_M-imatrix.gguf`** | `894.9 MiB` (`-29.1%`) | Smaller laptops / faster load — identical `0/251` critical leak protection | [HF](https://huggingface.co/YOKSHITH/zeroleak) · [Kaggle](https://www.kaggle.com/models/yokshithkuchipudi/zeroleak/Gguf/run3-iq3_m-imatrix-gguf) |
| **`adapter/`** | LoRA (`r=16, α=32`) | Loading directly on top of full-precision `Qwen/Qwen3.5-2B` | [HF](https://huggingface.co/YOKSHITH/zeroleak) |

---

## Benchmarks

<p align="center">
  <img src="docs/assets/benchmarks.svg" alt="ZeroLeak Benchmarks and Model Footprint" width="100%" />
</p>

All scores are `model+regex` in **`STRICT` mode** (policy filtering cannot hide a miss) with containment matching. Every number maps to a committed JSON file in `results/`. Full history and disclosed fixes: [results/CHANGELOG.md](results/CHANGELOG.md).

| System / Variant | Size | Synthetic Test (`300 + 60 clean`) | Hand-Written Check (`198`) |
|---|---|---|---|
| Regex only (`v1.4`) | `<1 ms` | `F1 0.454` · `33/251` (`13.1%`) leaked · `0/60` FP | — |
| Base `Qwen3.5-2B` + regex | `1.32 GB` | `F1 0.480` · `9.2%` leaked · `56/60` FP | — |
| **`zeroleak-run3-Q4_K_M.gguf`** | `1.32 GB` | **`F1 0.994` · `0/251` leaked · `0/120` FP** | **`F1 0.726` · `3/75` (non-bugs) · `0/59` FP** |
| **`zeroleak-run3-IQ3_M-imatrix.gguf`** | `894.9 MiB` | `F1 0.960` · **`0/251` leaked · `0/120` FP** | `F1 0.692` · **`3/75` (non-bugs) · `0/59` FP** |

- **Hand-written `3/75` misses** are not real leaks: (1) a card already redacted with `XXXX`, (2) a fabricated 20-char `ghp_` token (real tokens are ≥36 chars), and (3) a test key literally containing `"fake"` (skipped by `is_dummy()`).
- **`IQ3_M` vs. `Q4_K_M` tradeoff:** zero additional critical leaks (`0/251` synthetic, `3/75` same non-bugs hand-written). The lower `macro-F1` (`0.960` vs. `0.994`) comes from `q4_K` tied embeddings mislabeling some `EMAIL`/`FINANCIAL_AMT` spans as `FINANCIAL_ID` — still masked at `CRITICAL` risk.

---

## Quick Start

### 1. Local Service + Web UI *(easiest)*
```powershell
python -m zeroleak.service --port 8765 --model models\zeroleak-run3-IQ3_M-imatrix.gguf --device Vulkan1
```
Open **`http://127.0.0.1:8765/`** in your browser:
1. Paste sensitive text → click **Protect Text** → **Copy Masked**.
2. Paste the masked text into ChatGPT / Claude / Gemini.
3. Paste the AI's reply into box 2 → click **Restore Values**.

*(Use `models\zeroleak-run3-Q4_K_M.gguf` for the standard `1.32 GB` build. Omit `--device Vulkan1` on CPU-only machines.)*

### 2. Everyday Shortcuts *(optional)*

| Surface | Setup / Command | How to Use |
|---|---|---|
| **Windows Explorer Right-Click** | `python scripts/install_windows_menu.py` *(HKCU, no Admin)* | Right-click any `.txt .log .md .env .csv .json .yaml .yml` → **Mask with ZeroLeak**. Writes `<name>.masked<ext>`. |
| **Global Clipboard Hotkeys** | `python scripts/hotkey_protect.py --mode BALANCED` | `Ctrl+C` → **`Ctrl+Alt+M`** masks clipboard; copy AI reply → **`Ctrl+Alt+R`** restores clipboard. |
| **Chrome / Edge / Brave Ext.** | Load unpacked `extension/` in `chrome://extensions` | Add `--allow-extension-origin chrome-extension://<ID>` to `zeroleak.service`, paste token from `%LOCALAPPDATA%\ZeroLeak\token` into popup, right-click selected text. |
| **CLI** | `python -m zeroleak.cli protect --mode BALANCED < file.txt` | Add `--model-url http://127.0.0.1:8080` for local AI, or use `zeroleak.cli demo` for interactive round-trip. |

---

## Development, Tests & Roadmap

```powershell
python -m pytest -q                                             # 69 tests (scanner, align, vault, service, UI, Explorer)
python -m zeroleak.datagen train --n 2000 --out data/train      # regenerate synthetic seeds
python -m zeroleak.audit data/train/seed.jsonl --test data/test/test_*.jsonl
python -m zeroleak.evaluate --system regex                      # results/regex.json
```

> **About dataset files:** The `.jsonl` datasets are excluded from git because they contain synthetic secret-*shaped* strings (which trigger GitHub's secret scanner). Regenerate them with `python -m zeroleak.datagen` or check hashes in [data/test/MANIFEST.md](data/test/MANIFEST.md).

### Planned v2 (`~278 MB` Multilingual INT8 ONNX Encoder)
Prototype scripts are ready in [scripts/prep_bio.py](scripts/prep_bio.py) and [scripts/train_encoder_onnx.py](scripts/train_encoder_onnx.py) to swap Stage 2 to a ~278M encoder (`XLM-RoBERTa` / `IndicBERTv2` / `mDeBERTa-v3`) quantized to INT8 ONNX for faster CPU/in-browser inference and broader language coverage.

---

## Documentation
- [MODEL_CARD.md](MODEL_CARD.md) — full model card, evaluation breakdown & honesty notes
- [results/CHANGELOG.md](results/CHANGELOG.md) — complete dated evaluation log & disclosed fixes
- [docs/02-zeroleak-spec-v2.md](docs/02-zeroleak-spec-v2.md) — product spec & source of truth
- [docs/03-architecture.md](docs/03-architecture.md) — detailed stages, contracts & flows
- [docs/04-edge-cases.md](docs/04-edge-cases.md) — every edge case and how it's handled
- [docs/05-data-and-eval.md](docs/05-data-and-eval.md) — datasets, audit gate & metrics

## Honest Limits
ZeroLeak lowers the risk of accidental exposure — it does **not** guarantee that nothing leaks, does not parse image/PDF OCR scans yet, and does not replace human review for regulated documents. On real-world text, `macro-F1` (`0.726`) is lower than synthetic (`0.994`), primarily on unseen `INDIRECT_PII`, `MEDICAL_PHI`, `ORG_PRIVATE`, `USERNAME`, and written `PRIVATE_DATE` formats.
