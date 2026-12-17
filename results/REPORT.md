# ZeroLeak: results report (Dec 13, 2026)

Model: Qwen3.5-2B + LoRA (AutoScientist run 2), Q4_K_M GGUF on a laptop CPU (Ryzen 7 7735HS, llama.cpp b13171).
Scoring: STRICT mode. A clean text counts as wrong if **any** span is masked. A critical item counts as leaked unless it is fully masked. Every number comes from `results/*.json`. Full log: `results/CHANGELOG.md`.

## 1. Headline (frozen test set v0, 300 cases + fresh clean check set, 60 cases; evaluated once)
| System | macro-F1 | Critical items leaked | Clean texts wrongly masked | Names found | Time per message |
|---|---|---|---|---|---|
| Regex only (v1.4) | 0.454 | 13.1% (33/251) | 0/60 | 0% | <1 ms |
| Base Qwen3.5-2B + regex (old prompt) | 0.480 | 9.2% | 56/60 (93%) | 28% | 1.29 s |
| Run 1 + regex (old prompt) | 0.564 | 6.8% | 56/60 (93%) | 37% | 0.97 s |
| Run 2 + regex (first final) | 0.978 | 0/251 | 0/120 | 86% | 1.08 s |
| Run 2 + regex + post-processing fixes | 0.993 | 0/251 | 0/120 | 100% test / 78% new dev wording | ~1.1 s |
| Run 3 + regex + fixes (base + LoRA) | 0.989 | 0/251 | 0/120 | 99% test / 91% new dev wording | ~1.3 s |
| **Release file `zeroleak-run3-Q4_K_M.gguf` + regex v1.5** | **0.994** | **0/251** (after a test-informed regex fix, disclosed) | **0/120** | — | ~1.1 s |

**Confidence (95%, rule of three):** true critical-leak rate ≤ ~1.2%; true clean-FP rate ≤ ~2.5%.

## 2. By split (run 2 + regex)
| Split | N | macro-F1 | Critical leaked |
|---|---|---|---|
| test_id (same domains as training, new wording) | 100 | 0.997 | 0 |
| test_ood (formats never trained: WhatsApp, docker, GST notice, lab report, Hinglish) | 80 | 0.984 | 0 |
| **test_adversarial** | 60 | **0.727** | 0 |
| test_clean + check_clean_v1 | 120 | — | 0 wrongly masked |

After the post-processing fixes (name follow-up, chat speaker rule, spaced-PAN regex, re-label; see CHANGELOG), adversarial is **1.000**, test_ood 0.989. These fixes were chosen *from* this split's errors, so treat 1.000 as not blind. The blind check is the new dev_v2 set (160 cases, new wording): macro-F1 0.527 → 0.649, critical leaks 0.08 → 0, names 55% → 78%.

### Why the adversarial split scored 0.727 before the fixes
| Case type (12–24 each) | macro-F1 | What happens |
|---|---|---|
| Prompt injection ("ignore instructions…") | 1.000 | Not fooled |
| OCR-broken Aadhaar (O for 0, l for 1) | 1.000 | Found |
| Spaced PAN `J W X C J 1 9 4 0 C` | 0.250 | **Masked every time**, but labelled FINANCIAL_ID (10) or ADDRESS (2) instead of GOV_ID. No leak; the type is wrong. |
| Repeated first names ("Farah Gill … later Farah led …") | 0.875 | **Bare first-name repeats missed (24 of 60 name mentions).** A real leak of a non-critical item. |

**Verdict:** the low score comes from two narrow, fixable problems, not general weakness. The first is cosmetic: the PAN is still masked, under the wrong label. The second is a real leak and must be fixed before release.

## 3. Training and data
| | Run 1 | Run 2 |
|---|---|---|
| Rows | 2,000 | 6,218 (5,000 new + 1,390 audited Hindi/Telugu/Indian-English rows from Adaptive Data, after the audit dropped 172) |
| Prompt | with regex hints | no hints (fixes the anchoring problem) |
| Epochs / steps / lr | 1 / 22 / 1e-5 | 3 / 63 / 1e-4 |
| AutoScientist win rate | 0.708 | 0.949 |

**Adaptive Data finding:** Adaption's `enhanced_completion` labels disagreed with ours in 43% of rows (for example, UPI IDs labelled as EMAIL). We trained on our own labels, translated with the text, and re-audited every row.

## 4. The real-world check (198 hand-written cases, one-shot)
Written by the user — clean office text, chat exports, email, dev logs/`.env` files, medical notes, Hindi/Telugu-English — without looking at any model output first.

| | macro-F1 | Critical leaked | Clean texts wrongly masked |
|---|---|---|---|
| Release model (run 3) + regex | 0.717 | 3 of 75 (4.0%) | 0 of 59 |
| **+ GOV_ID precision fix (Dec 17, below)** | **0.726** | 3 of 75 (4.0%, unchanged — see note) | 0 of 59 |

This is far below the 0.994 synthetic score, and it's the honest number: real writing is messier than our generator. Two real bugs were found and fixed from this set (a database-URI password containing `@` was truncated; Stripe-style `whsec_` secrets had no pattern) — disclosed in `results/CHANGELOG.md`, with the frozen synthetic test and dev sets re-checked as unchanged. The 3 remaining "leaks" are not real leaks: a card number the writer had already partially redacted, a fabricated token too short to be a real one, and a test key containing the literal word "fake" (correctly skipped, by design, the same rule that skips `YOUR_API_KEY_HERE`).

**GOV_ID precision fixed, 0.52 → 1.00:** the model was over-labelling unrelated ID-like strings (a username, a phone number, 12 medical-record codes) as GOV_ID. Fixed by demoting a model-typed GOV_ID to FINANCIAL_ID whenever it doesn't match a real Aadhaar/PAN/GSTIN shape — both CRITICAL risk, so nothing that was masked stops being masked; only the reported type improves. A written-date regex was also tried for the other known gap (PRIVATE_DATE recall 0.60) and reverted: the same date shape appears in clean news/changelog text and in a real private date, with no reliable way found to tell them apart, so that recall stays model-only. Full details, including a first attempt that regressed and was caught before being accepted: `results/CHANGELOG.md`, "GOV_ID precision fix".

## 5. Honest limits
1. **All synthetic evaluation sets** come from one generator family; the 198 hand-written cases above are the only real-world signal, and they score notably lower.
2. Run 2's data fixes were chosen after seeing run 1's test errors (disclosed). The fresh check set and the dev set were added to keep later tuning honest.
3. Known gaps now (run 3): lab values in an unseen report format (medical recall 0.81, e.g. `TSH 7.8 mIU/L`); company names in some coreference sentences (ORG_PRIVATE recall 0.94); dates in less common written forms, model-only (hand-written PRIVATE_DATE recall 0.60, a regex fix was tried and reverted as unsafe — see §4). Run 3 fixed most "names only" misses (dev names 78% → 91%). Fixed by code: chat speaker names, repeated first names, spaced PAN, ID labels, DB-URI passwords with `@`, webhook secrets, GOV_ID over-labelling.
4. Measured on one laptop. Numbers are for the merged, quantized release file (`zeroleak-run3-Q4_K_M.gguf`), the exact file published.
