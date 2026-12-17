# 08 — Run 1 problems: research and fixes (Dec 13)

Run 1 results: `results/CHANGELOG.md`. Each fix below names the method, the source, and what we changed.

| # | Problem (measured) | Method | Source | What we changed |
|---|---|---|---|---|
| 1 | Hints made the model lazy: base found 45/48 hard critical spans without `PRE_DETECTED`, 10/48 with it | **Anchoring bias.** LLMs lean on the first information in the prompt; removing or neutralising the anchor is a mitigation | Lou et al. 2024, *Anchoring Bias in LLMs* ([arXiv:2412.06593](https://arxiv.org/abs/2412.06593)); Huang et al. 2025 ([arXiv:2505.15392](https://arxiv.org/abs/2505.15392)) | Prompt no longer contains regex hits. Regex and model run **independently**; results are merged after (union, longest span wins). `model.py`, `pipeline.py` |
| 2 | 93% of clean texts over-masked (env-var names, hashes, localhost, cities, public figures) | **Hard-negative training data** + **type-specific heuristic filters** after the model | Type-specific heuristics cut false positives in PII detection ([arXiv:2512.07814](https://arxiv.org/html/2512.07814v1)); hybrid rule+LLM confirmation improves precision ([arXiv:2510.07551](https://arxiv.org/html/2510.07551v1)); keeping benign code identifiers (git hashes) while redacting live secrets ([Polaris-Mist, arXiv:2612.00074](https://arxiv.org/abs/2612.00074)) | 6 clean templates + 2 "name vs value" templates (`datagen.TRAIN_V2`). New `filters.keep_model_span()` drops model spans that are certainly not private: placeholders, bare `UPPER_SNAKE` names, loopback addresses, hex hashes/UUIDs (unless typed as a secret), and values whose shape can't match the type. Applies to model spans only, never regex. |
| 3 | Indirect PII recall 0 in every system | Treat as **quasi-identifiers**: details that identify someone only in combination (role, relation, workplace, place) | Pilán et al. 2022, *Text Anonymization Benchmark* ([ACL Anthology](https://aclanthology.org/2022.cl-4.19/)) | Instruction now names quasi-identifiers. New train-only pools (8 relations × 5 contexts) and 3 templates. Train no longer shares indirect phrases or public figures with the test set (it did in run 1). |
| 4 | Regex misses: OCR-damaged Aadhaar, split PAN, bare account numbers | Train the model on the formats rules can't cover | Our own error analysis | 3 templates with **different** corruptions from the test (B/S/I swaps vs the test's O/l; `ABCDE 1234 F` vs the test's letter-by-letter spacing) |
| 5 | Too little training: 2,000 rows, 22 steps | More data and epochs | — | 6,218 rows (5,000 new seeds + 1,390 audited Hindi/Telugu/Indian-English rows from Adaptive Data − 172 dropped by the audit), 3 epochs |

## Adaptive Data finding (for the model card)
- 3,420 rows came back. We trained on `text` + `completion` (our labels, translated with the text), **not** `enhanced_completion`.
- `enhanced_completion` differs from our labels in **1,456 / 3,420 rows (43%)**. Examples: UPI ID labelled EMAIL; company names dropped; "bhai" pulled into a PERSON span.
- Audit of translated or localized rows: **1,390 kept**; 167 dropped as `span_not_in_text`, 51 unparseable, 2 bad type.

## Integrity notes
- Fixes 2–4 were chosen **after looking at run 1 errors on the test set**. That biases the test score in our favour. Mitigations:
  - every new template is worded fresh;
  - test values are blocked by the audit (12-word shingles + ID tokens);
  - **`data/check/check_clean_v1.jsonl`** (60 rows, new wording) was frozen *before* run 2 is evaluated, and we report it next to `test_clean`.
  - The 50 hand-written cases stay the cleanest real-world check.
- Regenerating the frozen test set gives byte-identical `text` + gold spans (verified Dec 13). Only the unused `pre_detected` field differs, because the scanner was fixed after the freeze.
- The audit dropped 172 rows whose only overlap with the check set was the generic token `127.0.0.1`.
