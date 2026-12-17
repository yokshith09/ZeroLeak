# 01 — Hackathon Strategy: Adaptive Intelligence Challenge

Prepared: 2026-12-04 · Team: 1 (solo) · Status: **Idea selection — no implementation yet**

Tags: **[Fact]** = from official page/docs · **[Assumption]** = believed, unverified · **[Estimate]** = my judgment/number · **[Gap]** = missing from official materials, must verify

Sources:
- Hackathon page: https://hackculture.io/hackathons/adaptive-intelligence-challenge
- Adaption docs: https://docs.adaptionlabs.ai/ · [AutoScientist quickstart](https://docs.adaptionlabs.ai/autoscientist-quickstart) · [Supported models](https://docs.adaptionlabs.ai/autoscientist/supported-models) · [Interpreting results](https://docs.adaptionlabs.ai/autoscientist/interpreting-results) · [Configure Adaptive Data](https://docs.adaptionlabs.ai/adaptive-data/configure-adaptive-data/) · [Download the model](https://docs.adaptionlabs.ai/autoscientist/download-the-model/)

---

## 1. Constraints and rubric summary

### Domain and theme
- One theme only: **"Build, Customize & Release Your Model."** Pick any domain; build/refine a dataset → train with AutoScientist → analyze with Visualize → release open weights. [Fact]

### Required technology (what each actually is)
| Tool | What it does (plain English) | How you call it |
|---|---|---|
| **Adaptive Data** — Invent a Dataset | Generates a training dataset from a written description of the behavior you want | App or Python SDK `adaption` [Fact] |
| Adaptive Data — Forge | Turns PDFs/docs/transcripts into training rows | App / API (document preprocessing) [Fact] |
| Adaptive Data — Blueprint / brand controls | Rules for length, tone, safety categories, hallucination mitigation, custom policy text | `brand_controls={...}` in `client.datasets.adapt` [Fact] |
| Adaptive Data — Expand | Adds similar/general rows, translates (242 languages) and localizes per country | `expand=`, `translate=`, `localize=` [Fact] |
| **AutoScientist** | Trains (SFT, or SFT→DPO), evaluates, tunes hyperparameters, repeats until `target_win_rate` or `max_iterations` | `client.autoscientist.create(...)` [Fact] |
| **Visualize** | Ask plain-language questions about your data; answers linked to exact rows | In-app [Fact]; API availability [Gap] |
| Hugging Face + Kaggle | Where the open weights must be published | Your own free accounts [Fact] |

Key technical facts from the docs:
- Base models include Qwen 3.5 (0.8B / 4B / 9B), Llama 3.2 3B, Gemma 3 4B, Mistral 7B, gpt-oss 20B, and larger. [Fact]
- **Minimum rows:** SFT 1,000 (base + augmentation); DPO 12,000; ≥26B Gemma / ≥35B Qwen / NVIDIA models need 10,000. 20,000 is the *recommended* quality target. [Fact]
- Multimodal (image) datasets **cannot be augmented** — must already have enough rows. [Fact]
- The built-in metric is **win rate**: adapted model vs base model, head-to-head on evaluations derived from your dataset. [Fact] This is platform-internal; judges ask for "measurable improvement over baseline", so we add our **own independent held-out evaluation** with objective metrics. [Assumption: judges value an external, reproducible metric]
- Download gives the **best iteration's checkpoint** as a LoRA adapter (`adapter_model.safetensors`, `adapter_config.json`, tokenizer). [Fact]
- Every data operation supports `estimate=True` → returns credit cost **without** spending. [Fact] Whether AutoScientist runs can be estimated the same way [Gap].
- One-click Hugging Face export reported by third-party news; app shows "Weights export". [Fact: app field exists per docs] [Gap: exact flow]

### Deliverables [Fact]
- Final submission on HackCulture: idea description, **Kaggle link, Hugging Face link**; optional GitHub repo, social post links, extra URL.
- Model released with **open weights on both** Kaggle and Hugging Face.
- Model card, documentation, enough detail to **reproduce results**.
- **Submission window: Dec 10 18:00 → Dec 17 23:59. Cannot be edited after submitting.**

### Judging criteria [Fact] — weights NOT published [Gap]
| # | Criterion |
|---|---|
| R1 | Measurable performance improvement over baseline |
| R2 | Quality and originality of the adapted training dataset |
| R3 | Real-world applicability and impact |
| R4 | Technical implementation and use of Adaptive Data, AutoScientist and Visualize |
| R5 | Open release quality (model card, docs, reproducibility) + submission on Kaggle and HF |

Note: Top-10 then "Adaption will select the top 3 winners based on its evaluation metrics" — those metrics are not specified [Gap].

### Key dates (today Fri Dec 4)
| Date | Event |
|---|---|
| Sat Dec 5 / Dec 12 | Weekly-challenge winners announced on Saturdays [Fact]; exact week windows [Gap] |
| Dec 10 18:00 | Submission window opens [Fact] |
| Dec 16 18:00 | AMA 2 (last chance to ask questions) [Fact] |
| **Dec 17 23:59** | **Hard deadline** [Fact]; timezone not stated, assume IST [Assumption] |
| Dec 19 / Dec 21 | Top-10 / Top-3 announced [Fact] |

### Budget and infrastructure
| Resource | Amount | Note |
|---|---|---|
| Adaption credits | 1,000 + 250 on signup, **no top-ups** [Fact] | Bonus credits for social posts and weekly challenges [Fact]; amounts [Gap] |
| Cost per AutoScientist run | Unknown [Gap] | Example in docs: augmenting rows quoted at 40 credits [Fact, single example only] |
| Training compute | Provided by Adaption [Fact] | No local GPU needed for training |
| Evaluation / demo compute | Free Kaggle Notebooks or Google Colab GPU [Assumption: free GPU tiers available to you] | A 4B model in 4-bit fits a free T4-class GPU [Estimate] |
| Hosting | Hugging Face Hub + Kaggle Models (free) [Assumption] | |
| Cash cost | ₹0 expected [Estimate] | |

**Credit rule of thumb [Estimate]:** ~15% exploration/estimates, ~55% one main data + training pipeline, ~30% held in reserve for one corrective re-run. Always call `estimate=True` first.

### Weekly challenge (you want to join this week's)
- Winner = **top Adaption credit usage in that week's window + a LinkedIn post**; no HackCulture submission needed. [Fact]
- Conflict: credits are finite and not topped up [Fact]; burning credits only to top the leaderboard can starve the final model. [Estimate]
- **Strategy:** spend this week's credits on *real* pipeline work (dataset build + first AutoScientist run), and publish a LinkedIn post about it. Don't spend credits just to climb the leaderboard. Post also earns bonus credits [Fact; amount Gap].
- This week's window may close as early as **Sat Dec 5** [Gap] — ask in the WhatsApp group / support@hackculture.in.

### Missing from official materials [Gap]
1. Criterion weights and the "evaluation metrics" used for the top 3.
2. Whether a specific public benchmark is expected, or any baseline is acceptable.
3. Credit cost of an AutoScientist run; bonus credit amounts.
4. Weekly-challenge window boundaries; deadline timezone.
5. Whether a LoRA adapter (vs merged full weights) satisfies "open weights"; Kaggle format (Kaggle Models vs Dataset).
6. Visualize API; whether Expand handles code-mixed text (e.g., Hinglish).
7. Your own skill profile — assumed: comfortable with Python and notebooks, not an ML researcher. [Assumption]

---

## 2. Eight candidate problem statements

Likelihood of others building something similar is my judgment, not research. [Estimate]

### C1 — GST Invoice → Ledger JSON (private, small model)
- **User:** Indian small-business bookkeepers / CA-office staff.
- **Pain:** Manually re-typing invoice data (GSTIN, HSN, taxable value, CGST/SGST vs IGST) into accounting software. [Assumption]
- **Solution:** 4B model converts invoice text into a strict JSON schema, including choosing CGST+SGST vs IGST from place of supply.
- **Differentiation:** India-specific tax logic + deterministic validators (GSTIN checksum, totals add up).
- **Tech fit:** Invent a Dataset (synthetic invoices), Forge (sample PDFs), Blueprint (strict JSON, hallucination mitigation), Expand (similar rows), AutoScientist (SFT).
- **Data:** Synthetic invoices generated from structured records → labels correct by construction. No real customer data needed.
- **MVP:** Text in → JSON out; eval = field-level F1, JSON validity, tax-type accuracy.
- **Demo (4 min):** Paste 3 messy invoices → base vs adapted side by side → validator shows green/red → metric table.
- **Others similar:** Medium (invoice extraction is common; GST-specific less so).

### C2 — "ScamShield": multilingual scam-message triage
- **User:** Everyday phone users in India (especially elderly/first-time digital users) and the family members/bank helpdesks who field "is this real?" questions.
- **Pain:** SMS/WhatsApp scams (fake KYC, OTP requests, fake delivery, "digital arrest") arrive in Indian languages and code-mixed text; legitimate bank/OTP messages look similar. [Assumption: widely reported problem; no user research done]
- **Solution:** Small model reads a message and returns `{verdict, scam_type, red_flags, what_to_do}` **in the message's language**.
- **Differentiation:** Trained on *twin pairs* — each scam paired with a near-identical legitimate message — so it learns red flags, not topics.
- **Tech fit:** Invent a Dataset (twins by scam type), Expand translate + localize (Hindi, Telugu, Tamil, …), Blueprint (calm tone, no shaming, safety), Visualize (coverage by language × scam type), AutoScientist (SFT). Strongest use of the full toolchain.
- **Data:** Synthetic messages generated per (scam_type, language, legit/scam) → labels by construction; fictional bank/brand names only; plus ~100 hand-written held-out messages for a real-world check.
- **MVP:** 8 scam types, 4–5 languages, JSON verdict; eval = verdict macro-F1 per language, legit false-alarm rate, JSON validity.
- **Demo (4 min):** Paste a Telugu fake-KYC SMS and its genuine twin → base model fails/mislabels → adapted model flags red flags in Telugu → per-language metric chart.
- **Others similar:** Medium (spam classifiers are common; multilingual twin-pair scam triage less so).

### C3 — Farmer advisory assistant in Indian languages
- **User:** Smallholder farmers, agri-extension workers.
- **Pain:** Advice is in English or unavailable locally. [Assumption]
- **Solution:** Q&A model on crop/pest advice translated via Expand.
- **Differentiation:** Low — very common hackathon idea.
- **Tech fit:** Forge + Expand strong.
- **Data:** Public advisories (license [Gap]); correctness of agronomic answers cannot be verified solo.
- **MVP:** Q&A in 2 languages; eval only via win rate / LLM judge.
- **Demo:** Ask pest question in Hindi → answer.
- **Others similar:** High.
- **Verdict:** ⚠ Clear user, but correctness unsupported → wrong advice can harm crops. **Rejected.**

### C4 — Discharge-summary simplifier for patients
- **User:** Patients/caregivers.
- **Pain:** Medical jargon.
- **Solution:** Rewrite summaries in plain language and local languages.
- **Differentiation:** Low–medium.
- **Tech fit:** Blueprint safety, Expand.
- **Data:** Needs clinical text (privacy) → synthetic only; medical fidelity unverifiable solo.
- **MVP / Demo:** Before/after rewrite.
- **Others similar:** High.
- **Verdict:** ⚠ Clear user, solution unsupported (safety/fidelity can't be shown in 13 days). **Rejected.**

### C5 — Government-scheme notice → plain-language eligibility checklist
- **User:** Citizens and CSC (Common Service Centre) operators.
- **Pain:** Dense circulars; unclear "am I eligible, what documents do I need?" [Assumption]
- **Solution:** Convert notices into a fixed checklist (eligibility, documents, deadline, where to apply) in regional languages.
- **Differentiation:** Medium–high.
- **Tech fit:** Forge (circular PDFs) strong, Expand, Blueprint.
- **Data:** Public circulars (licensing/reuse [Gap]); ground truth needs manual labeling → slow.
- **MVP:** 1 language, checklist JSON; eval = field accuracy on ~50 hand-labeled notices.
- **Demo:** Upload circular → checklist.
- **Others similar:** Medium.
- **Verdict:** Viable, but labeling cost is high for a solo builder.

### C6 — Text-to-SQL for a small-shop database (pharmacy/kirana)
- **User:** Shop owners asking "which items expire this month?"
- **Pain:** No analyst; can't write SQL. [Assumption]
- **Solution:** Model translates questions into SQL for a fixed schema.
- **Differentiation:** Low (text-to-SQL is crowded).
- **Tech fit:** Invent a Dataset, Expand; Blueprint weak fit.
- **Data:** Synthetic schema + Q/SQL pairs; execution accuracy is objective.
- **MVP:** One schema, execution accuracy.
- **Demo:** Questions → SQL → results table.
- **Others similar:** High.
- **Verdict:** Reliable but weakly differentiated.

### C7 — Kubernetes manifest generator with validator-based eval
- **User:** Junior DevOps engineers.
- **Pain:** YAML errors and insecure defaults. [Assumption]
- **Solution:** Generate manifests with secure defaults; eval with schema validation + policy checks.
- **Differentiation:** Medium.
- **Tech fit:** Invent, Blueprint (policy rules); Expand/multilingual unused → weaker R4.
- **Data:** Synthetic; objective validators.
- **MVP / Demo:** Request → manifest → validator pass rate.
- **Others similar:** Medium.
- **Verdict:** Solid but under-uses the platform; general-purpose code models are strong here (low headroom) [Assumption].

### C8 — "Benchmark booster": push a 0.8B model's math-reasoning score
- **User:** Unclear (nobody needs a slightly better 0.8B math scorer).
- **Pain / Solution:** Fine-tune for a leaderboard number.
- **Differentiation:** Low; R3 near zero.
- **Tech fit:** AutoScientist only.
- **Verdict:** ⚠ Impressive tech, unclear user. **Rejected.**

---

## 3. Comparison tables

### 3a. Official rubric — PROVISIONAL (unweighted, 1–5; official weights unknown)
| Cand. | R1 Improvement | R2 Dataset | R3 Impact | R4 Tool use | R5 Release* | Sum |
|---|---|---|---|---|---|---|
| C1 GST → JSON | 5 | 4 | 4 | 3 | 4 | 20 |
| **C2 ScamShield** | 4 | 5 | 5 | 5 | 4 | **23** |
| C3 Farmer (rej.) | 2 | 3 | 5 | 4 | 3 | 17 |
| C4 Medical (rej.) | 2 | 3 | 4 | 3 | 3 | 15 |
| C5 Scheme checklist | 3 | 4 | 4 | 5 | 3 | 19 |
| C6 Text-to-SQL | 5 | 3 | 3 | 3 | 4 | 18 |
| C7 K8s manifests | 4 | 3 | 3 | 2 | 4 | 16 |
| C8 Benchmark (rej.) | 4 | 2 | 1 | 2 | 4 | 13 |

*R5 depends mostly on execution, not the idea. All scores [Estimate].

### 3b. Team-fit ranking (1–5)
| Cand. | Theme relevance | User value | Differentiation | Solo feasibility | Tech depth | Reliability | Demoability | Sum |
|---|---|---|---|---|---|---|---|---|
| **C2 ScamShield** | 5 | 5 | 4 | 4 | 4 | 3 | 5 | **30** |
| **C1 GST → JSON** | 5 | 4 | 3 | 5 | 4 | 5 | 5 | **31** |
| C5 Scheme | 5 | 4 | 4 | 3 | 3 | 3 | 4 | 26 |
| C6 SQL | 4 | 3 | 2 | 4 | 4 | 5 | 4 | 26 |
| C7 K8s | 3 | 3 | 3 | 4 | 4 | 5 | 3 | 25 |
| C3 Farmer | 4 | 5 | 2 | 3 | 3 | 2 | 4 | 23 |
| C8 Benchmark | 4 | 1 | 2 | 4 | 4 | 4 | 2 | 21 |
| C4 Medical | 3 | 4 | 2 | 2 | 3 | 2 | 3 | 19 |

All scores [Estimate].

---

## 4. Top 2 and trade-offs

| | **C2 ScamShield** | **C1 GST → JSON** |
|---|---|---|
| Wins on | Impact, dataset originality, full use of Expand/Blueprint/Visualize (R2–R4) | Measurability, label correctness, reliability (R1) |
| Loses on | Headroom risk: base models may already detect English scams well | Uses Expand weakly; invoice extraction is a more familiar idea |
| Biggest risk | Small improvement over baseline | Looks "less original" to judges |
| Demo emotion | High (real harm, local language) | Medium (practical, dry) |

**Recommendation: C2 ScamShield** — it scores highest on the official rubric (provisional) and showcases the sponsor's headline features (242-language Expand, Blueprint). Execution reliability is slightly lower, so the fallback is decided by a 1-hour test, not by gut feeling (see the Dec 4 update below: C1 is no longer the fallback). No idea is guaranteed to win.

### Update (Dec 4): competitive signal on C1
- User reports a "GST Invoice Validator" won last week. Weekly challenges are judged on **credit usage + LinkedIn post**, not idea quality [Fact], so this is not evidence judges prefer GST ideas. The specific winner could not be confirmed from the official page [Gap].
- Public Hugging Face work on synthetic Indian GST invoices already exists, e.g. the dataset `Divya52/indian-gst-invoices` (with IGST/CGST "flip" error injections) and the dataset `priyansh2308/statute-indian-gst-sft` [Fact: found on HF; unknown whether these are hackathon entries].
- Effect: C1's dataset originality (R2) drops from 4 → 2 [Estimate]. **C1 is no longer a good fallback.** Fallback becomes "harder C2" (code-mixed text + red-flag explanation + false-alarm rate), then C5.
- Practices adopted from that approach (all strengthen R1/R2/R5 for C2):
  1. Evaluate the base model before any fine-tuning (already step 1).
  2. **Labels verified by an independent program**, not by the generator: a rule-based checker confirms each scam row actually contains its declared red flag (OTP request, link, urgency, payment demand) and each legit twin does not; rows that fail are dropped and the drop rate is reported.
  3. Private test set, frozen before training, never uploaded to Adaption.
  4. Report held-out metrics, never training accuracy or win rate alone.

### Strong alternative: C9 — "PayslipGuard" (Indian salary-slip validator)
Built to match the strengths of the GST-validator approach (program-verified labels, recent rule changes, objective errors) in a space where a quick search found **no public payslip-validator dataset or model** [Fact: one web search on Dec 4; not exhaustive].

- **User:** Salaried employees checking their monthly payslip; HR/payroll staff in small firms without payroll software.
- **Pain:** Payslip errors are hard to spot, and the rules changed recently:
  - **Four Labour Codes in force since 21 Nov 2025** — "wages" redefined; allowances above 50% of total pay count toward wages, affecting PF/gratuity ([Business Standard](https://www.business-standard.com/finance/personal-finance/4-labour-codes-take-effect-nationwide-here-s-what-s-changing-for-workers-125112100866_1.html), [TaxGuru](https://taxguru.in/corporate-law/major-indias-labour-codes-era-workers-employers.html)) [Fact: per news sources; verify against official notification].
  - **New-regime slabs (FY 2025-26):** 0–4L nil, 4–8L 5%, 8–12L 10%, 12–16L 15%, 16–20L 20%, 20–24L 25%, >24L 30%; 87A rebate up to ₹12L; ₹75,000 standard deduction ([1 Finance](https://1finance.co.in/blog/new-tax-regime-slbabs-fy-2025-26-rates-rebate-amp-examples-ay-2026-27/)) [Fact: secondary source; verify on incometax.gov.in]. FY 2026-27 slabs under the Income-tax Act, 2025 [Gap — must verify].
  - Base models trained before these changes likely apply outdated rules → real headroom [Assumption — test it].
- **Solution:** Model reads a payslip (text) and returns `{errors: [{code, field, found, expected, explanation}]}`.
- **Error types (MVP: 8):** E1 gross ≠ sum of earnings · E2 net ≠ gross − deductions · E3 net pay in words ≠ figure · E4 PF not 12% of PF wage / ceiling misapplied · E5 PF computed on basic although allowances exceed 50% (Labour Codes) · E6 ESI deducted above / missing below the wage ceiling · E7 TDS projected with outdated slabs or missing 87A rebate / standard deduction · E8 professional tax wrong for the state (3 states only). PF/ESI/PT thresholds [Assumption — verify on EPFO/ESIC/state sites before coding].
- **Labels:** a Python rules engine generates correct payslips, injects known errors, and re-checks every row independently → labels correct by construction **and** verified. Private test set frozen before training.
- **Tech fit:** Invent a Dataset (varied company formats, wording), Blueprint (strict JSON, no invented errors), Expand (explanations in Hindi/Telugu), Visualize (error-type × salary-band coverage), AutoScientist (SFT, ≤4B model).
- **MVP eval:** per-error-type precision/recall, "clean payslip" false-alarm rate, expected-value accuracy, JSON validity — base vs adapted.
- **Demo (4 min):** A real-looking payslip with 2 hidden errors (outdated slab TDS + Labour-Code PF) → base misses both → adapted flags both with the expected amounts → metric table.
- **Others similar:** Low–medium [Estimate].
- **Main risks:** (1) rules must be correct — wrong rules = wrong labels; keep scope narrow (resident, <60, new regime, monthly payslip). (2) Small models are weak at arithmetic → score error *detection* first, exact amounts second. (3) Not tax advice — say so in the model card.

| | C2 ScamShield | **C9 PayslipGuard** | C1 GST (crowded) |
|---|---|---|---|
| R1 improvement (headroom) | Uncertain | Likely high (recent rules) | High |
| R2 dataset originality | High | High | Low (public datasets exist) |
| R3 impact | High (fraud harm) | High (every salaried employee) | Medium |
| R4 tool use | Strongest (Expand core) | Good (Expand for explanations) | Good |
| Label reliability | Generated + rule check | Program-computed, exact | Program-computed |
| Main risk | Low headroom | Rule correctness | Originality |

All cells [Estimate]. **Decision rule:** run both 1-hour base-model tests; build the one with the bigger gap between base model and correct answers. If they're tied, pick C9 (more reliable labels).

### Rejected on Dec 4: IPC → BNS legal model
Crowded: public BNS datasets and fine-tuned models already exist on Hugging Face (e.g. `GSMS-B/Indian-Legal-QA-BNS-BNSS-BSA`, `CHKishore/indic-criminal-law-llm-v1`, `NamanAnand66/Nyaya-1.5B`) [Fact].

### New front-runner: C10 — "AlertBridge" (disaster alerts → verified local-language SMS)
- **User:** District/state disaster-management alert officers who must push cyclone, flood, heat-wave and lightning warnings to citizens in local languages. India's CAP-based alert system SACHET already sends alerts in many Indian languages ([NDMA SACHET](https://sachet.ndma.gov.in/), [NIDM report](https://nidm.mha.gov.in/PDF/TrgReports/2025/February/Report_07February2025pk.pdf)) [Fact]. How its translations are produced today [Gap].
- **Pain:** An alert that gets the time, place, severity or action wrong in translation can cost lives. Small open models are weak in lower-resource languages (Odia, Assamese, Bengali…) [Assumption — tested in the 1-hour check]. Unicode SMS has a tight length limit, so the message must be short **and** exact.
- **Solution:** A ≤4B open model that turns an English alert (CAP fields: hazard, severity, area, time window, instruction) into a short SMS in the target language, keeping every critical fact intact. It is a **draft for a human officer to approve**, not an autonomous sender.
- **The ONE differentiator — "zero-fact-loss" verification:** every output is checked by an independent program that confirms each critical fact survived translation:
  - numbers and times match,
  - the district name matches its official local-script spelling (lookup table),
  - the severity word for the colour level (red/orange/yellow) is present,
  - the action instruction is present,
  - the text is in the correct script,
  - it fits the SMS length limit.

  Training rows that fail the check are dropped; the same checker produces the headline metric.
- **Labels:** alerts are generated from structured records (known facts by construction) → Expand translates/localizes → checker filters. Private test set frozen first.
- **Tech fit:** Invent a Dataset (realistic alert variety), **Expand translate + localize (core — Adaption's 242-language feature)**, Blueprint (short, calm, imperative tone; no added facts — hallucination mitigation), Visualize (failure rate by language × hazard), AutoScientist (SFT, Qwen 3.5 4B / Gemma 3 4B).
- **Metrics (base vs adapted):** fact-preservation rate (all facts kept), per-fact error rate, length compliance, correct-script rate, chrF vs reference (secondary — references come from Expand, so this is partly circular; disclosed).
- **Demo (4 min):** A cyclone alert for a coastal district goes in → base model drops the landfall time or misspells the district in Odia (checker turns red) → adapted model passes every check (green) → per-language fact-preservation chart.
- **Others similar:** Low [Estimate — one search found the official system but no open fine-tuned model].
- **Risks:**
  - You can't personally judge fluency in every language → rely on the fact checker plus a small native-speaker spot-check, and state this limit.
  - Expand quality in lower-resource languages is unknown [Gap].
  - Safety framing is essential: human approval, no claims of deployment readiness.
  - Public alert feeds: terms of use [Gap] → use them only as style references and generate the alerts synthetically.

| | C9 PayslipGuard | **C10 AlertBridge** |
|---|---|---|
| Impact story | Money errors | Life-safety |
| Headroom | Likely (new rules) | Likely large (low-resource languages) [Assumption] |
| Label verification | Exact calculator | Exact fact checker (+ secondary fluency metric) |
| Use of Adaption tools | Good | Strongest (Expand is central) |
| Crowding | Low–medium | Low |
| Main risk | Rule correctness | Translation fluency hard to verify solo |

All ratings [Estimate]. **Recommendation: C10 first, C9 as fallback** — decided by the 1-hour base-model test on 20 alerts × 3 languages.

### Riskiest assumption
> The base model (e.g., Qwen 3.5 4B) is **not** already good at this task, so fine-tuning yields a clear, measurable improvement. [Assumption]

### Validation (< 1 hour, ~0 Adaption credits)
1. Write 40 messages: 20 scams + 20 legitimate twins across English, Hindi, Telugu, Tamil (fictional brand names).
2. In a free Kaggle/Colab notebook, prompt the **base** model with the JSON schema.
3. Measure: verdict accuracy, legit false-alarm rate, JSON validity, response-language match.
4. **Decision rule [Estimate]:** if base verdict accuracy ≥ 90% **and** JSON validity ≥ 95% in every language → headroom too small → switch to C1 (run the same 1-hour test on 20 invoices).

---

## 5. Selected solution — ScamShield (pending validation)

### MVP (must-have)
1. **Dataset:** twin-pair messages for 8 scam types (fake KYC, OTP sharing, fake delivery fee, lottery/prize, job/task scam, instant-loan app, electricity disconnection, authority impersonation / "digital arrest") + legitimate twins; generated with Invent a Dataset; translated/localized with Expand into **Hindi, Telugu, Tamil** (+ English). Target ≥ 1,000 base rows; augment toward the recommended 20,000 only if credits allow. [Fact: 1,000 minimum]
2. **Blueprint rules:** concise, calm, non-shaming tone; never ask for personal data; always end with a safe action (e.g., call the bank number printed on your card).
3. **Visualize:** check coverage by language × scam type × legit/scam; screenshots go in the model card.
4. **AutoScientist:** SFT on a ≤4B model (Qwen 3.5 4B or Gemma 3 4B) so it can run on free GPUs and plausibly on-device. [Fact: both are 1,000-row models]
5. **Independent evaluation:** held-out test split by *template family* (avoids leakage) + ~100 hand-written messages. Metrics: verdict macro-F1 per language, legit false-alarm rate, scam-type accuracy, JSON validity. Baseline = same base model, same prompt.
6. **Release:** LoRA adapter (+ merged weights if feasible) on Hugging Face and Kaggle; model card with metrics, data recipe, limitations; GitHub repo with eval notebook for reproducibility.
7. **Demo:** Gradio notebook with base vs adapted output side by side.

### ONE differentiator
**Twin-pair training data:** every scam has a near-identical legitimate counterpart in the same language, so the model must learn *red flags* (asks for OTP, urgency, unofficial link) rather than topics ("bank" ≠ scam). This directly lowers false alarms on genuine messages — a measurable, explainable result.

### Optional (only if MVP is done by Dec 13)
- Hinglish / code-mixed messages (if Expand supports it [Gap]).
- More languages (Bengali, Marathi, Kannada).
- Public Hugging Face Space demo (CPU may be too slow for 4B → would need the 0.8B variant). [Estimate]
- 0.8B "on-device" variant for comparison.

### Explicit scope cuts
- No Android/SMS app, no WhatsApp bot, no backend service.
- No screenshots/images (multimodal datasets cannot be augmented [Fact]).
- No live URL/phone-number reputation lookups.
- No DPO (needs 12,000 rows [Fact] → credit risk).
- No real people's messages or real bank/brand names in training data.

---

## 6. Feasibility and risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Low headroom over base | Medium [Estimate] | High | 1-hour validation; fall back to C1 |
| Credits run out mid-pipeline | Medium [Estimate] | High | `estimate=True` before every run; 30% reserve; smallest viable row count |
| Synthetic data artifacts inflate scores | Medium | Medium | Template-family split + ~100 hand-written test messages reported separately |
| Translation quality in Telugu/Tamil | Unknown [Gap] | Medium | Spot-check 20 rows per language yourself; report it honestly in the model card |
| Export/upload friction (LoRA vs merged) | Low–Med | Medium | Test HF + Kaggle upload by Dec 11 with the first checkpoint |
| Live demo failure | Low–Med | High | Pre-recorded backup video + static results table |
| Late submission / no-edit rule | Low | Critical | Submit by **Dec 16 night**, not Dec 17 23:59 |

### Timeline (13 days)
| Dates | Work | Done when |
|---|---|---|
| Dec 4–5 | Sign up, API key, 1-hour validation, decide C2/C1; LinkedIn post #1 (weekly challenge) | Decision recorded |
| Dec 5–7 | Build twin dataset (Invent + Expand + Blueprint), Visualize checks, hand-written test set | ≥1,000 clean rows + test set frozen |
| Dec 7–9 | AutoScientist run 1, download checkpoint, independent eval | Baseline vs adapted metrics table |
| Dec 9–11 | Optional run 2 (from reserve); upload to HF + Kaggle | Both links live |
| Dec 11–14 | Demo notebook, backup video, LinkedIn post #2 | Demo runs end-to-end twice |
| Dec 14–16 | Model card, README, reproducibility check, AMA 2 questions | A fresh notebook reproduces the eval |
| Dec 16 | **Submit on HackCulture** | Confirmation received |

---

## 7. Demo path (3–5 minutes)
1. **0:00–0:30** — Problem: a genuine bank OTP SMS and a fake "KYC expired" SMS look alike, in Telugu.
2. **0:30–1:30** — Base model on 3 twin pairs: misses the scam or flags the genuine one.
3. **1:30–2:30** — Adapted model on the same inputs: correct verdict, red flags and safe action in the same language.
4. **2:30–3:30** — Results: per-language F1 and false-alarm rate, baseline vs adapted, plus the AutoScientist win-rate chart.
5. **3:30–4:30** — How it was built: Invent → Expand → Blueprint → Visualize → AutoScientist → HF + Kaggle links.

---

## 8. Fallback plans
| Trigger | Fallback |
|---|---|
| Validation shows low headroom | First make C2 harder (code-mixed text, red-flag explanation, false-alarm rate); if still flat, switch to **C5 scheme checklist**. C1 is deprioritised: GST invoice datasets and models already exist publicly |
| Credits below reserve before training | Cut to 1,000 base rows, smallest model (Qwen 3.5 0.8B), no augmentation |
| Expand can't do a language well | Drop that language; keep 2–3 strong ones |
| AutoScientist win rate flat | Follow the docs: bigger model capacity, more epochs, augment toward 20,000 rows ([Interpreting results](https://docs.adaptionlabs.ai/autoscientist/interpreting-results)) — only within the credit reserve |
| One-click HF export unavailable | Manual upload of the adapter with `huggingface_hub`; Kaggle Models upload via UI |
| Live demo breaks | Play the recorded video; show the static metric table |

---

## PPT / Presentation Framework
Status: To be supplied separately.
Authoritative source: [INSERT PATH OR REFERENCE]
Do not generate or replace slide content or the existing presentation framework.

---

## 9. Next action
1. **You:** register on HackCulture (if not done) → sign up on Adaption via the referral link from registration → create an API key (Settings → API keys) and keep it private (environment variable `ADAPTION_API_KEY`, never committed).
2. **You:** ask in the WhatsApp group when this week's weekly-challenge window closes.
3. **Me (on your go-ahead):** prepare the 40-message validation set and the base-model test notebook, then we run the 1-hour validation and lock C2 or C1.
