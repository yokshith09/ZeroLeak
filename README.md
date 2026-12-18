# ZeroLeak

Offline privacy firewall for text you're about to paste into cloud AI. It masks personal data and secrets with reversible placeholders on your own machine, then restores the real values in the AI's reply.

> Status: Released (65 deterministic tests passing; run 3 LoRA merged into `zeroleak-run3-Q4_K_M.gguf` and compact `zeroleak-run3-IQ3_M-imatrix.gguf`). Without the local model, ZeroLeak runs in **regex-only** mode and will miss contextual PII such as names.

## Quick start
```
python -m pytest -q
python -m zeroleak.cli protect --mode BALANCED < my_log.txt
python -m zeroleak.cli demo            # protect → paste AI reply → restore
```
With the local model: `--model-url http://127.0.0.1:8080` (local `llama-server` only — e.g. `llama-server -m models\zeroleak-run3-IQ3_M-imatrix.gguf --host 127.0.0.1 --port 8080 -c 4096 -ngl 99 --device Vulkan1 -np 1 -fa on` for the `894.9 MiB` compact build, or `zeroleak-run3-Q4_K_M.gguf` for the `1.32 GB` standard build).

Data and evaluation:
```
python -m zeroleak.datagen train --n 2000 --out data/train     # synthetic training seeds
python -m zeroleak.audit data/train/seed.jsonl --test data/test/test_*.jsonl
python -m zeroleak.evaluate --system regex                     # results/regex.json
```
The test set in `data/test/` is frozen (see `data/test/MANIFEST.md`). Score history is in `results/CHANGELOG.md`.

> The actual `.jsonl` data files (training, test, dev, check, hand-written) are **not** in this
> git repo — they're full of secret-*shaped* synthetic strings by design, which trips GitHub's
> secret scanner on every push. Regenerate them with `python -m zeroleak.datagen`, or get the
> frozen copies from the Kaggle release linked below. Hashes are in `data/test/MANIFEST.md`.

## Release
- Model (Hugging Face): https://huggingface.co/YOKSHITH/zeroleak
- Model (Kaggle): https://www.kaggle.com/models/yokshithkuchipudi/zeroleak
- Model card with full evaluation results and honest limits: [MODEL_CARD.md](MODEL_CARD.md)

Built for the Adaptive Intelligence Challenge by Adaption x HackCulture.

## Docs
- `docs/02-zeroleak-spec-v2.md`: what we build and why (the source of truth)
- `docs/03-architecture.md`: stages, data contracts, user flow
- `docs/04-edge-cases.md`: every edge case and how it's handled
- `docs/05-data-and-eval.md`: datasets, audit gate, frozen test set, metrics
- `docs/06-submission-checklist.md`
- `docs/architecture.svg`: one-page picture of the whole system
- `docs/07-learn-zeroleak.md`: learn every concept hands-on, plus build tasks

## Limits
ZeroLeak lowers the risk of accidental exposure. It does not guarantee that nothing leaks, and it does not replace human review for regulated documents.
