# ZeroLeak

Offline privacy firewall for text you're about to paste into cloud AI. It masks personal data and secrets with reversible placeholders on your own machine, then restores the real values in the AI's reply.

> Status: Day 1. The deterministic pipeline is done and tested (49 tests). The fine-tuned model (Stage 2) is in training. Without it, ZeroLeak runs in **regex-only** mode and will miss contextual PII such as names.

## Quick start
```
python -m pytest -q
python -m zeroleak.cli protect --mode BALANCED < my_log.txt
python -m zeroleak.cli demo            # protect → paste AI reply → restore
```
With the local model: `--model-url http://127.0.0.1:8080` (llama-server, local only).

Data and evaluation:
```
python -m zeroleak.datagen train --n 2000 --out data/train     # synthetic training seeds
python -m zeroleak.audit data/train/seed.jsonl --test data/test/test_*.jsonl
python -m zeroleak.evaluate --system regex                     # results/regex.json
```
The test set in `data/test/` is frozen (see `data/test/MANIFEST.md`). Score history is in `results/CHANGELOG.md`.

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
