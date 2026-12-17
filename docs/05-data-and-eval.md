# ZeroLeak — Data & Evaluation Plan

## 1. Row format (training and test)

```json
{"id": "tr-000123", "domain": "dev|email|finance|indian|clean|injection",
 "text": "…the raw input…",
 "pre_detected": [{"text": "...", "type": "GOV_ID"}],
 "spans": [{"text": "Ananya Rao", "type": "PERSON"}]}
```
- `pre_detected` (legacy, prompt v1 only) was produced by running the scanner on `text`. Prompt v2 (Dec 13) ignores it.
- On upload to Adaption it is converted to `prompt` (instruction + `<TEXT>`) and `completion` (`{"spans":[…]}`) via `column_mapping`.

## 2. Training slices (target ≈ 3,000 rows; minimum 1,000 [Fact])

| Slice | Rows | Source | Notes |
|---|---|---|---|
| General PII | 900 | `nvidia/Nemotron-PII` [Gap: confirm license + schema] | map labels to our 15 types |
| Finance / long text | 450 | `gretelai/synthetic_pii_finance_multilingual` [Gap: license] | multi-paragraph, repeated mentions |
| Developer secrets vs dummies | 450 | our generator (+ `Samsung/CredData` only if it holds no live secrets [Gap]) | `.env`, logs, configs, DB URIs |
| Indian formats + Hinglish + indirect | 550 | our generator + Adaption `adapt` (estimate first) | spaced/noisy IDs, UPI, IFSC, "X's brother at Y depot" |
| Clean negatives | 400 | our generator: code with dummy keys, public news-style text with public figures | `{"spans": []}` |
| Prompt injection | 250 | our generator | real PII + "ignore instructions" text |

## 3. Audit gate (`python -m zeroleak.audit train.jsonl --test data/test/*.jsonl`)
Every row must pass:
1. Valid JSON; `type` is one of the 15 types.
2. Every `spans[].text` occurs verbatim in `text`.
3. (removed in v2: `pre_detected` check)
4. Clean-negative rows have `spans == []`.
5. **Leakage:** no training `text` shares a 12-word sequence with any test row, and no synthetic ID value appears in both.

Rows that fail are dropped; the drop count per reason goes into the model card.

## 4. Frozen test set (`data/test/`, created Day 1, never uploaded)

| Split | N | Built how |
|---|---|---|
| `test_id` | 100 | same generators, different personas/templates/seeds |
| `test_ood` | 80 | new templates: WhatsApp export, Terraform/Docker, GST notice, lab report, Hinglish chat |
| `test_adversarial` | 60 | injection, OCR noise, spaced IDs, coreference traps |
| `test_clean` | 60 | zero-PII docs, public news, code with dummies |
| `test_handwritten` | 50 | **written by hand**, realistic; the non-circular check |

## 5. Metrics (`zeroleak/metrics.py`)
- **Containment match:** a gold span counts as found if a predicted span covers its offsets. Precision uses the reverse check (a prediction counts as correct if it covers some gold span).
- **CLR** = missed gold CRITICAL spans / all gold CRITICAL spans.
- **FP0** = clean cases with ≥ 1 mask / clean cases.
- Per-type P/R/F1 and macro-F1; schema validity; dummy preservation.
- Every table has 6 rows: Presidio, regex-only, base 0-shot, base + regex, fine-tuned, fine-tuned + regex (Q4).

## 5b. Adaption run log
| Date | What | ID | Result |
|---|---|---|---|
| Dec 12 | Upload raw seeds (`seed_pc.jsonl`, prompt/completion, `raw`) | `15ec6242-5913-42c0-9b46-e0a7e95b262d` | succeeded, 2,000 rows, train-ready |
| Dec 12 | Upload adaptation input (`seed_adapt.jsonl`, text/completion/domain, `adapt`) | `4ebb1ec4-bf0c-4fbd-a777-bdf26f074bc0` | awaiting adaptation |
| Dec 12 | Estimate: Blueprint + translate hi/te 25% + localize IN-en 25% + dedup, no prompt rephrase | same | **35 credits, ~35 min** (not launched) |
| Dec 12 | `recommend_autoscientist_hyperparameters`, Qwen3.5-2B | raw seeds | LoRA r16/α32, 1 epoch, lr 1e-5, cosine, all-linear |
| Dec 12 | **Launched** the adaptation above (35 credits) | output `48e15f2c-d5e5-43c7-b825-ea352a800484` | running |
| Dec 12 | Training cost check (web app order summary, not launched) | — | **AutoScientist training 0 credits** (free-month voucher active); optional augmentation 90 credits per 9,000 domain rows + 90 per 9,000 general rows |
| Dec 12 | Verified stored rows: downloaded `15ec…`, compared with local | — | 2,000/2,000 identical, no redaction. (`[card number redacted]` seen in the web preview came from our browser tool's text extraction, not Adaption.) |
| Dec 12 | Scanner fix (Aadhaar inside a spaced card) → regenerated seeds → re-uploaded **v2** raw | `916659f3-c80c-4e54-a877-9f9b96e12d1e` | **use this one**; `15ec…` is superseded |
| Dec 12 | **AutoScientist run 1**: Qwen3.5-2B, LoRA r16/α32, 1 epoch, lr 1e-5, max 2 iterations, target win rate 0.7, no augmentation, 0 credits (voucher) | `b85c6106-15bf-4b28-8571-32c0fdf891ec` | succeeded, win rate 0.708, 22 steps; artifact is zstd tar (extract with `tar -xf`) |
| Dec 13 | Adaptive Data run finished: 3,420 rows; 1,390 translated/localized rows pass our audit | `48e15f2c-d5e5-43c7-b825-ea352a800484` | done |
| Dec 13 | Run 2 dataset (prompt v2, no hints): 6,218 rows | `e37d3908-ece6-4be2-869e-7d48c85f0b52` | ready |
| Dec 13 | **AutoScientist run 2**: Qwen3.5-2B, LoRA r16/α32 all-linear, 3 epochs, lr 1e-4, max 2 iterations, target 0.8 | `440b9ffa-c2b9-4166-ab99-aa9d475ea270` | succeeded, win rate 0.949; final test: macro-F1 0.978, critical leak 0/251, clean FP 0/120 (see results/CHANGELOG.md) |
| Dec 13 | Run 3 dataset (local, not uploaded yet): `data/train/run3_pc.jsonl`, 7,286 rows = seed_v4 (6,000; 29 new templates: names-only, varied medical, Slack/Teams/Telegram/SMS/email chat, decoys; 50 train-only first names, 30 surnames, 16 medical phrases) + 1,390 audited Indic rows; audit dropped 104 (`127.0.0.1` literal shared with check set) | `5d539291-4050-414e-a0b5-fc56485beb7c` | uploaded raw, ready (7,286 rows) |
| Dec 13 | **AutoScientist run 3**: same settings as run 2 (Qwen3.5-2B, LoRA r16/α32 all-linear, 3 epochs, lr 1e-4, cosine, max 2 iterations, target 0.8) | `a9c1e730-c8e2-44d0-ad82-a8ffd581e4a3` | succeeded, win rate 0.929; dev 0.985 (CLR 0, FP 0); final test 0.989, CLR 0/251, clean FP 0/120. **Release model.** |

Adapted rows are **downloaded and re-audited locally** (every span must still appear verbatim) before any of them is used for training. Rows that fail are dropped and counted.

## 6. Error taxonomy after run 1
Every miss or false positive is labelled with one of: `missed_indirect`, `missed_noisy_id`, `missed_unlabeled_secret`, `dummy_masked`, `public_masked`, `wrong_type`, `injection_obeyed`, `invalid_json`, `hallucinated_span`. Patch rows target the top 3 buckets.

## Eval sets and their roles (Dec 13)
| Set | Rows | Role |
|---|---|---|
| `data/test/` | 300 | frozen, one-shot final numbers |
| `data/check/check_clean_v1.jsonl` | 60 | frozen before run 2, one-shot clean-FP check |
| `data/dev/dev_v2.jsonl` | 160 | Dec 13 dev set for coref, spaced PAN, chat formats (tuning only) |
| `data/dev/` | 200 | the only set used for tuning filters, rules and data |
| `data/test/test_handwritten.jsonl` | 198 | Dec 17, frozen, one-shot real-world check (user-written). **Store it here, but never glob `data/test/*.jsonl` for the synthetic 300-case score — evaluate it from a copy in its own folder, or the two sets mix.** sha256 prefix `E00B5A40079676A0`. |
