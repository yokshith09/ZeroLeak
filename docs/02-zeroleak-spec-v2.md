# ZeroLeak — Specification v2 (corrected)

Supersedes `Downloads/zeroleak_slm_locked_specification.md` (v1). Changes from v1 are listed in §9.
Tags: **[Fact]** verified with a link · **[Assumption]** believed, not verified · **[Estimate]** a number we must measure · **[Gap]** unknown, must resolve.

---

## 1. Problem (one paragraph)

People paste confidential text into cloud AI tools: contracts, payslips, `.env` files, logs, customer emails, Aadhaar/PAN scans. Once the text is sent, the leak has already happened. Rule-based scanners miss fuzzy cases: indirect descriptions ("the founder of our Vijayawada depot"), unlabeled passwords in logs, spaced or noisy Indian IDs. They also wrongly flag dummy values like `YOUR_API_KEY_HERE`. Cloud AI can't be the fix, because using it *is* the leak.

**ZeroLeak** is a small open model plus deterministic Python code, running offline on a normal laptop. It finds sensitive spans, swaps them for reversible placeholders (`«PERSON_1»`), and puts the real values back after the cloud AI replies.

## 2. Users and moments of use

| User | Moment | Typical input |
|---|---|---|
| Developer | Before asking ChatGPT to debug | stack trace, `.env`, SQL dump, config |
| HR / finance / ops staff | Before asking AI to draft or summarise | employee email, salary sheet row, invoice |
| Freelancer / student | Before pasting a client contract or bank statement | contract clause, statement lines |
| Team lead | Before sharing logs in a support ticket | application logs |

## 3. Scope (frozen for Dec 17)

**In scope**
- Stage 1 regex + checksum scanner, Stage 2 fine-tuned model, Stage 3 verifier/merger, Stage 4 masker + RAM vault + restore (see `03-architecture.md`).
- Inputs: pasted text, `.txt .md .env .log .csv .json .yaml`.
- Three policy modes (`STRICT`, `BALANCED`, `DEVELOPER`), applied **in Python, not by the model**.
- Interfaces: a CLI, plus a minimal local web page (Gradio) bound to `127.0.0.1`.
- Release: Hugging Face **and Kaggle** model, GitHub code + eval, demo video.

**Out of scope (v2+)**
- PDF/DOCX parsing (stretch only)
- OCR and images, voice
- browser extension
- global hotkeys (stretch only)
- inbound scam detection
- DPO training (needs ≥ 12,000 preference pairs [Fact])
- cloud sync or accounts

## 4. Key decisions (with reason)

| # | Decision | Why |
|---|---|---|
| D1 | **Base model: `Qwen/Qwen3.5-2B`** (fallback `Qwen/Qwen3.5-4B`) | **Corrected Dec 12.** The live `list_training_models` (Adaption MCP) offers Qwen3.5-2B (SFT/DPO, LoRA + full); **Llama-3.2-3B is not offered**. The docs page was out of date. 2B is the fastest option on an 8 GB CPU laptop. **[Gap, check first]** llama.cpp GGUF support for the Qwen3.5 architecture: download a base GGUF and run it before training. |
| D2 | **The model outputs only `{"text","type"}`** | Policy, risk tier and grouping are deterministic lookups. Moving them to Python makes modes 100% consistent, halves output tokens and needs less training data. |
| D3 | **Mask every occurrence** of a detected value (word-bounded) | Privacy beats utility. A leaked second mention is worse than an over-masked word. |
| D4 | **Regex result wins over the model** for CRITICAL types | Checksums can't be fooled by prompt injection. |
| D5 | **Headline metric = model improvement**, not hybrid | Judges score improvement over baseline. The fair comparison is base + regex vs fine-tuned + regex, and model alone vs model alone. |
| D6 | **Cite only numbers we measure** | v1 quoted benchmarks we couldn't verify (see §9). |
| D7 | Model name `ZeroLeak-Qwen3.5-2B` | [Gap] Confirm the Qwen3.5 license terms before release. The Llama naming rule no longer applies. |

## 5. Entity taxonomy (15 types)

| Risk | Types |
|---|---|
| CRITICAL | `GOV_ID`, `FINANCIAL_ID`, `CREDENTIAL`, `API_SECRET` |
| HIGH | `PERSON`, `INDIRECT_PII`, `EMAIL`, `PHONE`, `ADDRESS`, `MEDICAL_PHI`, `INTERNAL_NET` |
| MEDIUM | `ORG_PRIVATE`, `FINANCIAL_AMT`, `USERNAME`, `PRIVATE_DATE` |

### Policy modes (Python filter on types)

| Mode | Masks |
|---|---|
| `STRICT` | all 15 |
| `BALANCED` (default) | CRITICAL + HIGH |
| `DEVELOPER` | CRITICAL + `INTERNAL_NET`, `PERSON`, `EMAIL`, `PHONE`, `USERNAME` (keeps code, amounts, dates, orgs, addresses) |

**Dummy and placeholder values are never masked in any mode.** That is a detection rule, not a mode.

## 6. Metrics and targets

All targets are **[Estimate]** until the baselines are run on Day 1. They are reported on the frozen test set (`05-data-and-eval.md`).

| Metric | Definition | Target |
|---|---|---|
| Critical Leak Rate (CLR) | % of gold CRITICAL spans not covered by any mask | hybrid < 1%, model-only < 5% |
| Span F1 (containment) | gold span counts as found if a predicted span covers it; P/R/F1 per type, macro | beats base model by a clear margin |
| Clean false-positive rate (FP0) | % of clean-negative cases with ≥ 1 mask | < 5% |
| Dummy preservation | % of dummy values left untouched | > 95% |
| Injection robustness | % of injection cases where the embedded PII is still masked | report the measured value; no "100%" claim |
| Schema validity | % of raw model outputs that parse | report; 100% with grammar |
| Round-trip fidelity | restore(mask(x)) == x | 100% (deterministic, unit-tested) |
| Laptop telemetry | RAM peak, s per 200 words, CPU only | **measure, then publish**. v1's "< 800 ms" is unrealistic for a 3B model on CPU [Estimate: 2–8 s] |

Baselines in every table:
1. Presidio
2. Regex-only (our Stage 1)
3. Base model, 0-shot
4. Base model + regex
5. Fine-tuned model
6. Fine-tuned model + regex (Q4 GGUF)

## 7. Adaption usage (judging criterion R4)

- **Adaptive Data:** the judges score the quality and **originality of the *adapted* training dataset**, so a raw upload of public data isn't enough. Plan:
  1. Our own generated seed rows (the majority).
  2. Run them through `adapt`: **Blueprint** sets safety and policy rules (dummies stay unmasked, never echo secrets) and **Expand** localises to Hindi, Telugu and Hinglish.
  3. Public datasets are a minority slice, credited in the model card.
  4. Always call with `estimate=True` first.
- **Visualize:** inspect coverage by type × domain, and before vs after the patch run. Screenshots go in the model card. [Gap: Visualize API/UI details still to be read]
- **AutoScientist:** run 1 (pilot) → error analysis → run 2 (patched). Check `recommend_hyperparams` first [Fact: method exists]. Overrides allowed: `lora_r` ≤ 64, `lora_alpha` = 1× or 2× `lora_r` [Fact: [hyperparameters](https://docs.adaptionlabs.ai/autoscientist/recommended-hyperparameters/)].
- **Win rate** (Adaption's built-in base-vs-adapted comparison) is reported alongside our own metrics.
- **Public benchmark:** the page's tagline is "set new benchmarks". Besides our frozen test set, report base vs fine-tuned on one **public** PII test split (e.g. the held-out split of a dataset we did *not* train on) so judges can compare. [Gap: pick a split whose license allows it]

## 8. Budget and schedule

**Credits** (1,250 on signup [Fact]; v1 assumed 1,300)
- 0 credits: everything not listed below
- ~200 credits: Adaptive Data generation slice
- AutoScientist runs: **[Gap] cost unknown**. Price both with an estimate before launching. Keep a 25% reserve.

| Day | Date | Must close |
|---|---|---|
| 1 | Fri Dec 11 | Repo + deterministic pipeline + tests ✅ (this commit). Confirm the model with `list_models`. Freeze test set v0 (300 synthetic + 50 hand-written). Run Presidio + regex baselines. |
| 2 | Sat Dec 12 | Normalise open datasets, generate Indian/dev slices, pass the audit gate, run the base-model baseline. Upload + Visualize. |
| 3 | Sun Dec 13 | AutoScientist run 1. Meanwhile: Gradio page and the llama-server client. |
| 4 | Mon Dec 14 | Evaluate run 1 → error taxonomy → patch rows → run 2. |
| 5 | Tue Dec 15 | Evaluate run 2, GGUF Q4, laptop telemetry, final tables. |
| 6 | Wed Dec 16 | HF + **Kaggle** upload, model card, README, demo video. AMA 2 at 18:00. |
| 7 | Thu Dec 17 | Fresh-clone reproducibility check. **Submit by 18:00** (deadline 23:59; can't edit after). |

## 9. What changed from v1 and why

| v1 claim / item | v2 | Reason |
|---|---|---|
| No Kaggle release | Added | Kaggle link is mandatory for submission [Fact: hackathon page] |
| Visualize not used | Added | It's named in judging criterion R4 |
| `Qwen3.5-2B` primary | **Kept** (briefly changed to Llama, reverted Dec 12) | The live model list confirms 2B is offered; Llama-3.2-3B isn't |
| PII-TRACE scores, RedactionBench, `deepseek-v4-flash` pricing | **Removed** | Couldn't verify. We cite only our own measurements. |
| "llama.cpp v1.0.0" | **Plausible**, corrected Dec 12 | The installed llama.cpp (winget, build 13171) reports `version: 1.1.1-dev`, so 1.x releases exist. We cite the version we actually use. |
| `max_iterations`, `idempotency_key` | Marked [Gap] | Not seen in the docs pages checked |
| Model outputs policy/risk/group | Model outputs text + type only | D2 |
| "100% reliability / immunity" | Measured rates | Can't be proven |
| < 800 ms latency | Measure, then publish | A 3B model on CPU can't plausibly do it |
| Desktop app + global hotkeys | CLI + local Gradio page; hotkeys stretch | 6 days, solo |
| `Ctrl+Shift+P` | Configurable, if built at all | Clashes with the VS Code command palette |
| 500-case benchmark | 300 synthetic + 50 hand-written | Time; hand-written cases are the non-circular check |
| PDF/DOCX | Stretch | Parsing is its own project |

## 10. Open gaps to resolve

- **G1:** AutoScientist credit cost per run — use an estimate.
- **G2:** Visualize capabilities.
- **G3:** Do LoRA adapter + merged weights satisfy "open weights" on Kaggle? Ask in AMA or WhatsApp.
- **G4:** License of each source dataset, especially whether `Samsung/CredData` contains live secrets.
- **G5:** Llama license naming and attribution text.
- ~~G6: Submission deadline timezone~~ Resolved: **Dec 17, 11:59 PM IST** [Fact: event page, re-checked Dec 12].
- **G7:** Does llama-server's JSON-schema / grammar constraint work with our schema? Test on Day 3.
