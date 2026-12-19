# ZeroLeak

Offline privacy firewall for text you're about to paste into cloud AI. It detects personal data and secrets on your own machine, replaces them with reversible placeholders (`«PERSON_1»`) **before** the text leaves your PC, and restores the real values in the AI's reply.

Built for the **Adaptive Intelligence Challenge** (`Adaption × HackCulture`). Everything runs locally on a normal laptop — no cloud sync, no telemetry, and raw input text is never logged.

## Release & Links
- **Hugging Face:** https://huggingface.co/YOKSHITH/zeroleak
- **Kaggle:** https://www.kaggle.com/models/yokshithkuchipudi/zeroleak
- **Model card & full limits:** [MODEL_CARD.md](MODEL_CARD.md)
- **Honest evaluation changelog:** [results/CHANGELOG.md](results/CHANGELOG.md)

### Available model builds
| Variant | Size | Notes |
|---|---|---|
| `zeroleak-run3-Q4_K_M.gguf` | `1.32 GB` (`1,261.7 MiB`) | Standard build — best label precision (`macro-F1 0.994` synthetic) |
| `zeroleak-run3-IQ3_M-imatrix.gguf` | `894.9 MiB` (`-29.1%`) | Compact build (`imatrix` + `q4_K` tied emb + dead `blk.24` pruned) — identical `0/251` critical leak protection |
| `adapter/` | LoRA (`r=16, α=32`) | Standalone adapter for `Qwen/Qwen3.5-2B` |

---

## How it works

ZeroLeak runs a fine-tuned local model (`Qwen/Qwen3.5-2B` + LoRA) and a deterministic Python scanner **independently**, then merges them by character offset behind a Python policy layer:

```text
Web UI (127.0.0.1:8765)   ─┐
Explorer right-click file  ├──► zeroleak.service ──► Scanner (regex + checksums)
Clipboard hotkeys          │    (per-session Vault,    + Local LLM (llama-server)
Chrome/Edge/Brave ext.    ─┘     auth token, locks)    + Filter & Policy (STRICT/BALANCED/DEVELOPER)
```

1. **Deterministic scanner (`zeroleak/scanner.py`):** catches structured IDs and secrets (PAN, Aadhaar Verhoeff, GSTIN, Luhn cards, IFSC, UPI, API keys, JWTs, PEM keys, DB URIs, private IPs/hosts, chat headers). Immune to prompt injection.
2. **Local AI model (`zeroleak/model.py`):** catches contextual PII that regex misses — person names, indirect descriptions, addresses, orgs, medical notes, OCR-noisy IDs, and unlabelled accounts/passwords.
3. **Filter, verify & policy (`zeroleak/filters.py`, `zeroleak/taxonomy.py`):** drops known non-private values (placeholders, env-var names, loopback), verifies every model span exists in the source text, and enforces `STRICT`, `BALANCED`, or `DEVELOPER` in Python.
4. **Offset masking & in-RAM Vault (`zeroleak/vault.py`):** masks by character offset (never global `str.replace`), keeps placeholder-to-value mappings in RAM only (30-minute TTL), and restores replies with fuzzy token matching.

If the local model is stopped, ZeroLeak **falls back to regex-only mode and warns explicitly** — it never silently pretends full AI protection is active.

---

## Quick start

### 1. Start the local ZeroLeak service + Web UI (easiest)
```powershell
python -m zeroleak.service --port 8765 --model models\zeroleak-run3-IQ3_M-imatrix.gguf --device Vulkan1
```
Open **`http://127.0.0.1:8765/`** in your browser:
- Paste sensitive text → **Protect Text** → **Copy Masked** → paste into ChatGPT / Gemini / Claude.
- Paste the AI's reply back → **Restore Values**.
- *(For the `1.32 GB` standard build, pass `models\zeroleak-run3-Q4_K_M.gguf`. Omit `--device Vulkan1` for CPU-only laptops.)*

### 2. Optional desktop & browser shortcuts
- **Windows Explorer right-click on files** (`.txt`, `.log`, `.md`, `.env`, `.csv`, `.json`, `.yaml`, `.yml` — no Admin required):
  ```powershell
  python scripts/install_windows_menu.py
  # Remove later: python scripts/install_windows_menu.py --uninstall
  ```
  Right-click any supported file → **Mask with ZeroLeak**. Creates `<name>.masked<ext>` beside the original.
- **Global clipboard hotkeys** (run in a separate terminal):
  ```powershell
  python scripts/hotkey_protect.py --mode BALANCED
  ```
  Copy text (`Ctrl+C`) → **`Ctrl+Alt+M`** masks clipboard → paste reply → **`Ctrl+Alt+R`** restores clipboard.
- **Chrome / Edge / Brave extension (Manifest V3):**
  1. Open `chrome://extensions` (or `edge://extensions` / `brave://extensions`) → enable **Developer mode** → **Load unpacked** → select `extension/`.
  2. Restart `zeroleak.service` with `--allow-extension-origin chrome-extension://<YOUR_EXT_ID>`.
  3. Paste the token from `%LOCALAPPDATA%\ZeroLeak\token` into the extension popup.
  4. Right-click selected text on any page → **ZeroLeak: Mask selection** / **Restore selection**.

### 3. CLI usage
```powershell
python -m zeroleak.cli protect --mode BALANCED < my_log.txt
python -m zeroleak.cli protect --mode BALANCED --model-url http://127.0.0.1:8080 < my_log.txt
python -m zeroleak.cli demo --mode BALANCED --model-url http://127.0.0.1:8080
```

---

## Evaluation results (`model+regex`, STRICT mode)

Measured on a frozen 300-case synthetic test set (+ 60 fresh clean cases, after disclosed regex/post-processing fixes) and a separate 198-case hand-written real-world check. Every number is backed by a JSON file in `results/`.

| System / Variant | Size | Synthetic test (`300 + 60`) | Hand-written check (`198`) |
|---|---|---|---|
| Regex only (`v1.4`) | `<1 ms` | `F1 0.454` · `33/251` (`13.1%`) leaked · `0/60` FP | — |
| Base `Qwen3.5-2B` + regex | `1.32 GB` | `F1 0.480` · `9.2%` leaked · `56/60` FP | — |
| **`zeroleak-run3-Q4_K_M.gguf`** | `1.32 GB` | **`F1 0.994` · `0/251` leaked · `0/120` FP** | **`F1 0.726` · `3/75` (non-bugs) · `0/59` FP** |
| **`zeroleak-run3-IQ3_M-imatrix.gguf`** | `894.9 MiB` | `F1 0.960` · **`0/251` leaked · `0/120` FP** | `F1 0.692` · **`3/75` (non-bugs) · `0/59` FP** |

- The `3/75` misses on the hand-written set are not real leaks: a card already redacted with `XXXX`, a fabricated 20-char `ghp_` token (real ones are ≥36 chars), and a key literally containing `"fake"` (skipped by `is_dummy()`).
- On `IQ3_M`, no critical items leaked vs. `Q4_K_M`; the `macro-F1` drop comes from `q4_K` tied embeddings mislabeling some `EMAIL`/`FINANCIAL_AMT` spans as `FINANCIAL_ID` (still masked at `CRITICAL` risk).

---

## Development, tests & roadmap

```powershell
python -m pytest -q                                             # 69 tests (deterministic + service/UI/Explorer)
python -m zeroleak.datagen train --n 2000 --out data/train      # regenerate synthetic seeds
python -m zeroleak.audit data/train/seed.jsonl --test data/test/test_*.jsonl
python -m zeroleak.evaluate --system regex                      # results/regex.json
```

> **Note on data files:** The `.jsonl` datasets are excluded from git because they contain secret-*shaped* synthetic strings (which trip GitHub's secret scanner). Regenerate them with `python -m zeroleak.datagen` or use hashes in [data/test/MANIFEST.md](data/test/MANIFEST.md).

**Next (v2 prototype in `scripts/`):**
- [scripts/prep_bio.py](scripts/prep_bio.py) & [scripts/train_encoder_onnx.py](scripts/train_encoder_onnx.py) — prototype pipeline to train a `~278 MB` INT8 ONNX multilingual encoder (`XLM-RoBERTa` / `IndicBERTv2` / `mDeBERTa-v3`) for faster CPU/in-browser inference and broader language coverage.

## Docs
- [docs/02-zeroleak-spec-v2.md](docs/02-zeroleak-spec-v2.md) — spec & source of truth
- [docs/03-architecture.md](docs/03-architecture.md) — stages, contracts & flows
- [docs/04-edge-cases.md](docs/04-edge-cases.md) — edge cases and handling
- [docs/05-data-and-eval.md](docs/05-data-and-eval.md) — datasets, audit gate & metrics
- [docs/architecture.svg](docs/architecture.svg) — one-page architecture diagram

## Honest limits
ZeroLeak lowers the risk of accidental exposure; it does **not** guarantee that nothing leaks, does not parse image/PDF OCR scans yet, and does not replace human review for regulated documents. See [MODEL_CARD.md](MODEL_CARD.md) for full caveats and per-type weaknesses.
