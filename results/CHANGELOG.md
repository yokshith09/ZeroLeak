# Results changelog (honesty log)

## 2026-12-12 — regex baseline, test set v0 (300 synthetic cases)
| System | macro-F1 | Critical leak rate | Clean FP rate |
|---|---|---|---|
| regex v1.0 | 0.425 | 0.195 | 0.000 |
| regex v1.1 | **0.443** | **0.131** | 0.000 |

**Disclosure:** regex v1.1 fixes a generic bug found by reading test-set misses. Keys with a prefix (`DB_PASSWORD`, `GH_TOKEN`) weren't matched. The fix is a general rule, covered by its own unit test (`test_B5b_prefixed_env_keys`), not by test rows. No test rows were changed. From now on, regex changes are made without looking at test results.

### regex v1.2 (Dec 12)
Fix: the Aadhaar pattern no longer matches the last 12 digits of a spaced 16-digit card. Found while inspecting **training** data, not test data. Unit test: `test_A12…`. Test-set scores are unchanged (0.443 / 0.131 / 0.000).

## 2026-12-13 — base model vs run 1 (test set v0, 300 cases, laptop CPU: Ryzen 7 7735HS, Q4_K_M, llama.cpp b13171)
| System | macro-F1 | Critical leak rate | Clean FP rate | PERSON recall | s/case |
|---|---|---|---|---|---|
| regex v1.2 | 0.443 | 0.131 | **0.000** | 0.00 | 0.0004 |
| base Qwen3.5-2B, model only | 0.331 | **0.060** | 0.930 | 0.42 | 1.35 |
| base + regex | 0.480 | 0.092 | 0.930 | 0.28 | 1.29 |
| run 1, model only | 0.389 | 0.060 | 0.930 | 0.50 | 1.07 |
| **run 1 + regex** | **0.564** | 0.068 | 0.930 | 0.37 | 0.97 |

Run 1: AutoScientist `b85c6106…`, 2,000 rows, 1 epoch (22 steps), Adaption win rate 0.708.
Findings:
- **Hints make the base model lazy:** on adversarial critical spans, base found 45/48 without `PRE_DETECTED` hints but only 10/48 with them. That's why base+regex leaks more than base alone.
- **Clean-text false positives (run 1, first 20 clean cases):** env-var *names* as API_SECRET (`GITHUB_TOKEN`, 14), cities as ORG/ADDRESS (9), hex hashes as FINANCIAL_AMT (4), `localhost:5432` as INTERNAL_NET (4), public figures as PERSON (2).
- **Indirect PII recall is 0** in every system.

## 2026-12-13 — pipeline v2 + run 2 data (details: docs/08-research-and-fixes.md)
- **Prompt v2:** `PRE_DETECTED` hints removed; regex and model now run independently. Run 1 was trained *with* hints, so run 1 numbers above use prompt v1.
- **Model-span filter added** (`zeroleak/filters.py`, 2 new tests, 52 pass).
- **Disclosure:** the run 2 data fixes were chosen from run 1's test-set errors. A fresh clean check set (`data/check/check_clean_v1.jsonl`, 60 rows) was frozen before evaluating run 2.
- **Run 2 data:** 6,218 rows, Adaption dataset `e37d3908…`.
- **Adaptive Data `enhanced_completion`** disagrees with our labels in 43% of rows; not used.

## 2026-12-13 — base model with pipeline v2 (no hints + model-span filter), before run 2
| System (base Qwen3.5-2B) | macro-F1 | Critical leak rate | Clean FP: test_clean (n=60) | Clean FP: fresh check (n=60) | PERSON recall |
|---|---|---|---|---|---|
| model+regex, v1 (hints) | 0.480 | 0.092 | 0.930 | — | 0.28 |
| **model+regex, v2** | **0.646** | **0.024** | **0.521** | 0.667 | **0.60** |
| model only, v1 | 0.331 | 0.060 | 0.930 | — | 0.42 |
| model only, v2 | 0.427 | 0.108 | 0.521 | 0.667 | — |
- First v2 attempt had a filter bug: shape rules dropped a real account number the model mistyped as FINANCIAL_AMT (critical leak rate 0.076 model+regex, 0.315 model-only). Fixed: the filter now drops only never-private values and never a critical-typed span except placeholders, env-var names and loopback. Table above is after the fix.
- Model-only critical leak rose (0.060 → 0.108). The new instruction makes the *untrained* base skip some AWS keys and GSTINs. The regex covers both (model+regex 0.024). Run 2 is trained on this instruction.
- The fresh check set is worse than test_clean (0.667 vs 0.521), as expected for unseen wording. Remaining base FPs: version tags as PRIVATE_DATE, a commit hash as GOV_ID (kept by design: critical type), public figures, cities.
- After this table: loopback-with-path (`127.0.0.1:9090/metrics`) is also dropped by the filter. Not re-measured yet; run 2 eval will include it.

## 2026-12-13 — RUN 2 FINAL (one-shot on test + check; no changes made after seeing these)
Pipeline: prompt v2 (no hints), model-span filter, scanner v1.4 (sandbox-number dummies, private-suffix hosts). Tuning used only `data/dev/` (200 rows).
| System | macro-F1 | Critical leak rate (N=251 critical items) | Clean texts wrongly masked | PERSON recall | s/case |
|---|---|---|---|---|---|
| regex v1.4 | 0.454 | 0.131 | 0/60 | 0.00 | <0.001 |
| base Qwen3.5-2B + regex (v1, hints) | 0.480 | 0.092 | 56/60 | 0.28 | 1.29 |
| run 1 + regex (v1, hints) | 0.564 | 0.068 | 56/60 | 0.37 | 0.97 |
| **run 2 + regex (v2)** | **0.978** | **0.000** | **0/60 test_clean, 0/60 fresh check** | 0.86 | 1.08 |
| run 2 model only | 0.972 | 0.016 | 0/120 | — | — |
- Splits, run 2 + regex: test_id 0.997 · test_ood 0.984 · **test_adversarial 0.727** (weakest: OCR/spaced IDs typed wrong, medical recall 0.81).
- Statistics: 0 leaks in 251 critical items → 95% upper bound ≈ 1.2% (rule of three). 0 wrong masks in 120 held-out clean texts → upper bound ≈ 2.5%.
- Dev (tuned on, so optimistic for FP): macro-F1 0.965, CLR 0/100 texts, clean FP 4/100 (one template: documented default password `'postgres'` kept masked on purpose).
- Caveats: all sets are synthetic and from the same generator family, so real-world numbers will be lower. Run 2 fixes were chosen from run 1's test errors (disclosed above). The 50 hand-written cases are still needed for a real-world check. Known gap: names in chat format (dev PERSON misses), deliberately not trained, to keep test_ood meaningful.
- Run 2: AutoScientist `440b9ffa…`, win rate 0.949, 63 steps, 3 epochs, lr 1e-4.

Remaining regex misses (critical) are by design the model's job: spaced PAN, OCR-noisy Aadhaar, plain bank account numbers.

## 2026-12-13 — Post-processing fixes (no retraining), tuned on dev only
Built after the run 2 final, from its error analysis. Disclosure: the gaps (coreference, spaced PAN, chat names) were found on the test adversarial split, so the "after fixes" test numbers below are no longer a blind first look.
Changes (all deterministic, unit-tested; edge cases C7–C10 in `docs/04-edge-cases.md`):
1. **Name follow-up:** after a multi-word PERSON ("Farah Gill"), later bare "Farah"/"Gill" get the same placeholder (case-sensitive, word-bounded).
2. **Surname extend:** a single-word model PERSON followed by a capitalised word takes that word too ("Nandini" → "Nandini Dutta").
3. **Chat speaker regex:** WhatsApp iOS/Android, Telegram, Teams and Slack header formats. A `[..time..]`, `date, time -` or `Name  11:20 AM` frame is required, so agenda/log lines (`9:30 Standup:`, `INFO:`) never match.
4. **Spaced PAN regex** (`WCPCG 4956 J`, `J W X C J 1 9 4 0 C`), only within 40 chars after the word "PAN".
5. **Re-label:** any masked value shaped like a PAN or GSTIN once spaces are removed becomes GOV_ID (only raises the label).
6. **Filter:** model PRIVATE_DATE spans that are only a time, a chat timestamp, a month or a weekday are dropped.

New dev set `data/dev/dev_v2.jsonl` (160 rows: coref, spaced PAN, 5 chat formats, 4 clean traps; seed 9301). Same run 2 model outputs, fixes off → on:
| Dev (n=360) | macro-F1 | Critical leak | Clean FP | PERSON recall |
|---|---|---|---|---|
| fixes off | 0.884 | 0.024 | 0.029 | 0.55 |
| **fixes on** | **0.945** | **0.000** | 0.029 | **0.78** |
- dev_v2 alone: 0.527 → 0.649. The critical leak came from spaced PAN `ABCDE 1234 F`, which neither regex nor model caught; now caught.
- Remaining gap (model, not code): in 17 of 64 dev_v2 coref cases the model returns **no spans at all** for plain "names only" sentences (meeting minutes, reference checks). In training, names nearly always appeared next to other PII. Fix = run 3 data, not more rules (a name list built from our own generator would be overfitting).
- Not fixed on purpose: the model sometimes types "the Pune account" / "four deals" as FINANCIAL_ID in STRICT mode. Dropping spans by type and shape could hide a real leak, so they stay.

**Frozen test + check after the fixes (one run each, same run 2 model; results `model_regex_run2_fixes_final_{test,check}.json`):**
| Run 2 + regex | macro-F1 | Critical leak (N=251) | Clean wrongly masked | PERSON recall | GOV_ID recall | MEDICAL recall |
|---|---|---|---|---|---|---|
| before fixes | 0.978 | 0/251 | 0/60 + 0/60 | 0.86 | 0.89 | 0.81 |
| **after fixes** | **0.993** | **0/251** | **0/60 + 0/60** | **1.00** | **1.00** | 0.81 |
- Splits: test_id 0.997 · test_ood 0.984 → 0.989 · **test_adversarial 0.727 → 1.000**.
- Read with care: the fixes target exactly the error types found on test_adversarial (60 cases, 12 per type), so 1.000 there is not a blind score. The honest estimate for unseen wording is dev_v2 (new templates): PERSON recall 0.78, macro-F1 0.649. Medical recall (0.81) is unchanged and needs run 3 data.

## 2026-12-13 — Run 3 dataset prepared (not trained yet)
Target: the model returns no spans for plain names-only sentences (17/64 dev_v2 coref cases), and medical recall is 0.81.
- Root causes found in the generator: the training data had only **12 first names and 10 surnames**, and the medical pool had **4 phrases**, the same 4 as in test. Run 3 adds train-only pools (50 first names, 30 surnames, 16 medical phrases) with no overlap with the test/dev name pools (checked by assert).
- 29 new templates (`TRAIN_V3`): 11 names-only (incl. Hinglish and Telugu-English), 5 medical, 5 chat formats that aren't WhatsApp (WhatsApp stays untrained so test_ood still measures an unseen format), 8 clean decoys (capitalised non-names, places named after people, public health text).
- Train-only values are drawn after the shared draws: frozen test and dev regenerate byte-identical in text and gold (verified on all 7 files).
- `run3_rows.jsonl` 7,390 → audit vs test + check + dev → 7,286 ok (104 dropped: the `127.0.0.1` literal also appears in the check set). 22% clean rows. MEDICAL_PHI spans 848, PERSON 6,652.

## 2026-12-13 — RUN 3 (trained on run3_pc, 7,286 rows) + two more code fixes
AutoScientist `a9c1e730-c8e2-44d0-ad82-a8ffd581e4a3` on dataset `5d539291…`: succeeded, win rate 0.929 (1 iteration; same hyperparameters as run 2). Win rates of different runs are scored on their own data and are not comparable.

**Dev first (the only tuning set).** Run 3 found all 3 dev passwords of the form `Falcon$8833?` but copied them without the last character, so one character showed (critical leak 1.8%, CREDENTIAL recall 0.85). Two code fixes, applied to both runs for a fair comparison:
- model CREDENTIAL/API_SECRET spans extend to the end of their whitespace token (secrets have no spaces; this only masks more);
- new regex `curl -u user:password` / `--user` (the scanner covered `scheme://user:pass@` only).

| Dev (n=360), same code | macro-F1 | Critical leak | Clean FP | PERSON recall | dev_v2 |
|---|---|---|---|---|---|
| run 2 + fixes | 0.945 | 0.000 | 0.029 | 0.78 | 0.649 |
| **run 3 + fixes** | **0.985** | **0.000** | **0.000** | **0.91** | **0.806** |
Only dip: EMAIL recall 0.97 (1 miss in 30).

**Frozen test + check, one run each after dev passed (results `model_regex_run3_final_{test,check}.json`):**
| | macro-F1 | Critical leak (N=251) | Clean wrongly masked | test_id | test_ood | test_adversarial |
|---|---|---|---|---|---|---|
| run 2 + fixes | 0.993 | 0/251 | 0/120 | 0.997 | 0.989 | 1.000 |
| **run 3 + fixes** | 0.989 | **0/251** | **0/120** | 1.000 | 0.982 | 0.971 |
- Test errors for run 3, analysis only (nothing changed after seeing them): 5 lab-report cases in test_ood (4× `TSH 7.8 mIU/L`, 1× a whole case missed: name and diagnosis); 3 company names in test_adversarial coref (ORG_PRIVATE, medium). Medical recall 0.81 is the same as run 2: lab values in an unseen report format are the gap.
- **Decision: run 3 is the release model.** The test difference is within a few spans, and test was partly a target of the Dec 13 code fixes. On new wording (dev), run 3 is clearly better: names 78% → 91%, wrong masks 2.9% → 0%.

## 2026-12-13 (late) — Release file built and re-tested
- Base weights `Qwen/Qwen3.5-2B` (sha 15852e8…) downloaded: 4,548,221,488 bytes, SHA-256 `aa33250c…80b1` matches HF.
- Merged run 3 LoRA with `scripts/merge_lora.py` (W += (α/r)·B·A, 96/96 layers, scale 2.0) → `models/zeroleak-run3-merged/` → GGUF f16 → `llama-quantize Q4_K_M` → **`models/zeroleak-run3-Q4_K_M.gguf` (1,322,976,224 bytes)**.

| Run 3, model+regex | Dev macro-F1 | Dev CLR | Dev clean FP | Test macro-F1 | Test CLR (N=251) | Clean FP test+check |
|---|---|---|---|---|---|---|
| base Q4 + LoRA (f16) | 0.985 | 0 | 0 | 0.989 | 0/251 | 0/120 |
| **merged release Q4_K_M** | 0.970 | 0 | 0 | 0.992 | **1/251** | 0/120 |
- The release file's one test leak (analysis only, not fixed): `P A N : S K R C S 9 7 5 4 R`. The label "PAN" is itself spaced, so the spaced-PAN regex (needs the word `PAN` within 40 chars) doesn't fire, and the merged Q4 model misses it where the LoRA version didn't.
- Dev drop 0.985 → 0.970 comes from type confusions (ADDRESS/GOV_ID precision, FINANCIAL_ID recall 0.92 typed as something else but still masked; dev CLR stays 0).
- **Open decision:** a spaced-label rule (`P A N`) would be a fix found on test. If made, it must be disclosed, checked on dev, and the test number reported as "after a test-informed fix".

## 2026-12-17 — Spaced PAN label rule (test-informed, disclosed)
- Change (written by Antigravity CLI, reviewed and validated here): `_PAN_CTX` now also accepts a spaced/dotted label (`P A N`, `p.a.n`) with word boundaries, `\bp[ .-]?a[ .-]?n\b`. New unit test `test_spaced_pan_label` (synthetic values; "company/span/japan" negatives). 61/61 tests pass.
- **Disclosure:** the gap was found on the frozen test (`test_adversarial-00014`), so the test number below is "after a test-informed fix", not blind.
- Release file `zeroleak-run3-Q4_K_M.gguf`, re-scored from its saved model outputs (no model change):
| | Dev macro-F1 / CLR / clean FP | Test macro-F1 | Test critical leak | Clean FP test+check |
|---|---|---|---|---|
| before | 0.970 / 0 / 0 | 0.992 | 1/251 | 0/120 |
| **after** | 0.970 / 0 / 0 | **0.994** | **0/251** | **0/120** |
- Regex alone on dev: clean FP still 0.

## 2026-12-17 (cont.) — Hand-written real-world test set (198 cases, user-written, one-shot)
User wrote 198 cases across 4 batches by hand (clean office text, chat exports, email, dev logs/.env, medical notes, Hindi/Telugu-English), without looking at any model output. 2 exact duplicates across batches removed; one markup typo (`[[INDIRECT_PII|INDIRECT_PII]]`) fixed before freezing. Frozen as `data/test/test_handwritten.jsonl` (sha256 prefix `E00B5A40079676A0`), separate from the synthetic `data/test/*.jsonl` so the 300-case number stays a pure synthetic benchmark — **evaluate it with a copy of this one file in its own folder, never with `--test-dir data/test` directly, or the synthetic 300-case split gets silently mixed in.**

First run (before any fix): macro-F1 0.709, **critical leak 6.67% (5/75)**, clean FP 0/59. Investigated every critical miss:

| Case | Cause | Verdict |
|---|---|---|
| `redis://cache:RedisP@ss2026@10.0.8.21:6379/0` | DB-URI password regex stopped at the first `@`, truncating a password that itself contains `@` | **real bug — fixed** |
| `key=whsec_8a9b7c6d5e4f3a2b1c0d9e8f7a6b5c4d` | no scanner pattern for Stripe-style `whsec_` webhook secrets | **real bug — fixed** |
| `card_last8=4111-XXXX-9082-3314` | the writer had already partially redacted the card with literal `X`s; no real value remains | not a bug |
| `ghp_a1b2c3d4e5f6g7h8i9j0` | 20 chars after the prefix; real `ghp_` tokens are always ≥36 chars (required to avoid false positives on short strings) | not a bug — unrealistic test value |
| `sk_test_FAKE7xQ2mN8pL4vR` | contains the literal word "fake"; `is_dummy()` is designed to skip "example"/"sample"/"placeholder"/"fake" values, same rule that correctly skips `YOUR_API_KEY_HERE` | not a bug — working as designed |

Fixed both real bugs (disclosed, found via this set, not `data/test/`):
- `_DB_URI_PW` now allows `@` inside the password, using greedy backtracking to the rightmost `@` that is followed by a host; 3 new unit tests (`test_db_uri_password_containing_at_sign`).
- New `API_SECRET` pattern `\bwhsec_[0-9A-Za-z]{16,}`; 1 new unit test (`test_webhook_signing_secret`).
- 63/63 unit tests pass. Dev (0.970/0/0) and the frozen 300-case test (0.994, 0/251, 0/120) are **unchanged** — neither fix touches a pattern present in those sets.

**After the fixes, one more run (final, reported in MODEL_CARD.md):**
| | macro-F1 | Critical leak (N=75) | Clean FP |
|---|---|---|---|
| before | 0.709 | 5/75 (6.67%) | 0/59 |
| **after** | **0.717** | **3/75 (4.0%)** | **0/59** |
- The 3 remaining misses are exactly the 3 non-bugs above (confirmed by re-inspection) — none is a real leak of a value that exists anywhere for real.
- This is the project's only real-world signal, and it is markedly weaker than the synthetic numbers (0.994 vs 0.717). The main driver: GOV_ID precision 0.52 (several non-PAN/Aadhaar 10–12 digit numbers get typed GOV_ID when model-only, still masked — not a leak, a type miss) and PRIVATE_DATE recall 0.60 (dates in less common written forms, e.g. `12 Mar 1987`, `03/05/1968`, inside a labeled "DOB:" field, are sometimes missed). These are new findings for `docs/08-research-and-fixes.md`, not yet addressed.

## 2026-12-17 (cont.) — GOV_ID precision fix (Antigravity CLI, brief + 2 corrections here)
Brief: `docs/09-antigravity-brief-recall-precision.md`, from the hand-written set's two measured weaknesses (GOV_ID precision 0.52, PRIVATE_DATE recall 0.60).

**Task 2 (GOV_ID precision) — kept.** The model over-labels unrelated ID-like strings (usernames, phone numbers, medical record codes: `smishra_fin`, `98492 31045`, `MRN-458921`, `HID-998877`, `E-78421`, 10 more) as GOV_ID. New rule in `pipeline._relabel`: a model-typed GOV_ID that doesn't match a real Aadhaar/PAN/GSTIN shape is demoted to FINANCIAL_ID — both CRITICAL risk, so masking is identical in every policy mode; only the reported type improves. First pass over-demoted OCR-damaged Aadhaar numbers (`2367944726O2`, the `O`-for-`0` test_adversarial cases) because the shape check required plain digits; fixed by normalizing OCR digit look-alikes (`O/o→0, l/I→1, B→8, S→5`) before the check.

**Task 1 (PRIVATE_DATE recall) — reverted.** A regex for written dates (`18 March 2027`, `December 16, 2026`) was added, then reverted after validation found it masks dates in clean news/changelog prose (`Release v3.12.0 (2026-11-30)`, `signed the deal... on December 16, 2026`) — the identical shape appears in private dates (DOB, joining date) and public ones, with no context signal found in time to tell them apart safely. Recall there stays model-only. 2 unit tests added (`test_gov_id_demoted_when_shape_does_not_match` incl. OCR case, `test_written_date_shape_not_overclaimed_by_regex`), 65/65 pass.

| | Dev (360) | Frozen test (300) | Hand-written (198) |
|---|---|---|---|
| before | 0.970 / CLR 0 / FP 0 | 0.994 / 0/251 / 0/120 | 0.717 / 4.0% (3/75) / 0/59 |
| **after** | **0.975** / 0 / 0 | **0.994** / 0/251 / 0/120 | **0.726** / 4.0% (3/75, same 3 non-bugs) / 0/59 |
| GOV_ID (hand-written) | — | — | precision 0.52 → **1.00** |

No regression anywhere; GOV_ID precision fix generalizes (pure relabeling, no leak-risk change). Two process notes: (1) a first implementation attempt regressed dev clean-FP (0→0.04) and frozen-test GOV_ID recall (1.0→0.91) via the same two bugs described above — caught by the standard dev+test re-check before anything was accepted, per this project's own validation discipline; (2) Antigravity CLI implemented both tasks from the brief but could not run its own validation in this environment (headless permission limits on shell commands) — validation, the regression catch, and both corrections were done in this session.

## 2026-12-18 — Compact GGUF variant: `zeroleak-run3-IQ3_M-imatrix.gguf` (`894.9 MiB`, `-29.1%`)
Goal: shrink `zeroleak-run3-Q4_K_M.gguf` (`1,261.7 MiB` / `1.32 GB`) without losing leak protection.
- Built a 40-chunk importance matrix (`llama-imatrix`, `--parse-special`) from 300 shuffled rows of `data/train/run3_pc.jsonl` formatted with `runs/run3/chat_template.jinja` (zero test/dev data used).
- Quantized `models/zeroleak-run3-f16.gguf` to `IQ3_M` with `--token-embedding-type q4_K` (shrinking the tied `token_embd.weight` from `397.85 MiB` `q6_K` to `272.81 MiB` `q4_K`) and `--prune-layers 24` (removing 15 unused `blk.24` NextN/MTP tensors, with `qwen35.attention.recurrent_layers` sliced `25 → 24` via `gguf-py`).
- **Why we stopped at `IQ3_M` (`894.9 MiB`) instead of `IQ3_XS` (`799.7 MiB`, `q3_K` emb):** on `data/dev/` (`N=360`), raw `model_only` evaluation caught a quality cliff that regex hid in hybrid mode — `IQ3_M` scored `model_only macro-F1 = 0.949 / CLR = 0.0176`, whereas `IQ3_XS` dropped to `model_only macro-F1 = 0.860 / CLR = 0.1588`.

| Variant (`model+regex`, STRICT) | Size | Dev (360) | Check clean (60) | Frozen test (300) | Hand-written (198) |
|---|---|---|---|---|---|
| `zeroleak-run3-Q4_K_M.gguf` (`run5_*_final`) | `1,261.7 MiB` | `0.975` / CLR `0` / FP `0` | FP `0/60` | `0.994` / `0/251` / FP `0/60` | `0.726` / `3/75` (4.0%) / FP `0/59` |
| **`zeroleak-run3-IQ3_M-imatrix.gguf`** | **`894.9 MiB` (-29.1%)** | **`0.977`** / CLR `0` / FP `0` | FP `0/60` | `0.960` / **`0/251`** / FP `0/60` | `0.692` / **`3/75` (4.0%)** / FP `0/59` |

- Result files: `results/model_regex_iq3m_{dev,check,test300,handwritten}.json` (measured on RTX 3050 6GB via `llama-server` `Vulkan1`, `0.61–1.19 s/case`).
- **Tradeoff:** critical leak protection (`0/251` synthetic, `3/75` same non-bugs hand-written) and clean-text FP (`0/120` synthetic, `0/59` hand-written) are unchanged. The `macro-F1` drop (`0.994 → 0.960` synthetic, `0.726 → 0.692` hand-written) comes from `q4_K` tied embeddings mislabeling some `EMAIL` and `FINANCIAL_AMT` spans as `FINANCIAL_ID` (`CRITICAL` risk, so they remain masked). Both variants are kept in the release.
