# ZeroLeak — Architecture

## 1. The idea in one picture

```
                        ┌──────────────────────── your laptop (offline) ────────────────────────┐
 raw text ──► Stage 0 ──► Stage 1 regex+checksum ──┐                                            │
 (paste/file)  chunker      (rigid IDs, secrets,   │                                            │
                            dummy filter)          ├─► Stage 3 align + merge ─► policy filter ─►│
                        └─► Stage 2 fine-tuned SLM ┘   (verify spans exist,     (STRICT /       │
                            (fuzzy, contextual,        fix offsets,            BALANCED /      │
                             Hinglish, indirect)       longest-span wins)      DEVELOPER)      │
                                                                                   │            │
                                                          Stage 4 masker + RAM vault           │
                                                          «PERSON_1», «API_SECRET_1» …         │
                        └──────────────────────────────────────────┬───────────────────────────┘
                                                                   ▼
                                                   masked text ──► ChatGPT / Claude / Gemini
                                                                   │
                        reply with placeholders ◄──────────────────┘
                                   │
                        Stage 4 restore (fuzzy token match, unknown/missing token report)
                                   ▼
                        reply with real values (only on your laptop)
```

**Only Stage 2 is trained with Adaption.** Everything else is plain, testable Python.

## 2. Each stage: what, why, input → output

### Stage 0 — Chunker (`zeroleak/model.py: chunk`)
- **What:** splits long text into ~3,000-character pieces (about 768 tokens) on line boundaries, with a 400-character overlap.
- **Why:** a small model reads a limited context, and shorter inputs are faster on a CPU. The overlap means a span cut by a boundary still appears whole in one of the two chunks.
- **In → out:** `text` → `[(offset, chunk_text), …]`

### Stage 1 — Pre-scanner (`zeroleak/scanner.py`)
- **What:** regular expressions + checksums:
  - **Aadhaar:** Verhoeff checksum, or a context word nearby
  - **PAN:** holder-type letter check
  - **GSTIN:** check character
  - **cards:** Luhn checksum
  - **plain patterns:** IFSC, UPI, email, Indian phone, private IPs
  - **known key prefixes:** `AKIA`, `ghp_`, `sk_live_` …
  - **other secrets:** PEM blocks, JWTs, DB-URI passwords, `password=` values
  - **dummy filter:** skips placeholder values.
- **Why:** rigid formats are best handled by exact code. It's instant (milliseconds), can't be talked out of its job by prompt injection, and gives a safety floor even if the model fails.
- **In → out:** `text` → `[Span(start, end, type, source="regex")]`

### Stage 2 — Semantic firewall model (`zeroleak/model.py`)
- **What:** fine-tuned `Qwen3.5-2B` (LoRA, trained via AutoScientist), run locally as a Q4 GGUF through `llama-server`.
- **Why:** finds what regex can't: indirect descriptions, names in Hinglish, unlabeled passwords in prose, noisy IDs. It also tells real values from dummies and public figures.
- **Input (prompt):**
  ```
  Find all private or secret data… (instruction, incl. what is NOT private)
  <TEXT>
  …chunk…
  </TEXT>
  ```
- **Output:** `{"spans":[{"text":"Ananya Rao","type":"PERSON"}, …]}`. Only text + type; the output stays short, so it's fast.
- **Why not output offsets?** Models are bad at counting characters. Text is easy for them, and Stage 3 finds the position.
- **Why no regex hints in the prompt?** v1 sent regex hits as `PRE_DETECTED`. Measured on run 1: the base model found 45/48 hard critical spans without hints, only 10/48 with them (anchoring). Since v2 the model and regex run independently and are merged in Stage 3. See `docs/08-research-and-fixes.md`.
- **Model-span filter (`filters.py`):** drops model spans that are certainly not private (placeholders, `UPPER_SNAKE` variable names, loopback, hashes/UUIDs, wrong-shape values). Never touches regex spans.

### Stage 3 — Verifier and merger (`zeroleak/align.py`)
- **What:**
  1. For each model span, find **every** occurrence in the chunk: exact match first, then a case- and separator-tolerant match. Short alphabetic spans use word boundaries.
  2. Drop spans that can't be found (model hallucinations) and count them.
  3. Shift chunk offsets to document offsets.
  4. Merge with the regex spans: overlapping spans → the longest wins; on a tie, higher risk wins, then regex.
  5. Apply the policy filter (a table in `taxonomy.py`).
- **Why:** the model can't place a mask anywhere the text doesn't actually contain, and every mask is an exact character range, so non-private text is never altered.
- **In → out:** regex spans + model spans → a clean, sorted, non-overlapping `[Span]`.

### Stage 4 — Masker, vault, restore (`zeroleak/vault.py`)
- **What:**
  - **Mask:** replace each span, right to left by offset, with `«TYPE_N»`. A session registry keeps the same value → same placeholder. A first name links to a known full name; an ambiguous first name gets its own number and a flag.
  - **Vault:** keeps the `placeholder → value` map **in memory only**, with a 30-minute expiry and `shred()`.
  - **Restore:** finds placeholders in the cloud reply even when the format drifts (`PERSON_1`, `[Person 1]`, `<person_1>` …) and puts the real values back. It reports `unknown_tokens` (invented by the cloud AI) and `missing_tokens` (dropped by it).
- **Why:** the cloud AI sees structure ("PERSON_1 emailed PERSON_2") but no real values, and the user gets a useful answer back with their own data restored, without anything leaving the laptop.

## 3. Data contracts

```python
Span(start: int, end: int, type: str, source: "regex" | "model")
ProtectResult(masked: str, spans: [Span], placeholders: {span_index: "«PERSON_1»"},
              report: {"counts_by_type", "unverified_model_spans", "ambiguous", "model_used", "warnings"})
RestoreResult(text: str, restored: int, unknown_tokens: [str], missing_tokens: [str])
```
Reports never contain raw values (edge case G7).

## 4. How a user uses it

```
1. Copy text (log / email / .env)
2. Open http://127.0.0.1:7860  (or: python -m zeroleak.cli protect < file)
3. Choose a mode → "Protect" → review the highlighted spans → "Copy masked"
4. Paste into ChatGPT, get an answer, copy the answer
5. "Restore" → see the real names and values back, with a diff; "Shred" when done
```
- If the model is off, it runs in regex-only mode with a visible warning.
- Nothing is written to disk; no network calls except to `127.0.0.1`.

## 5. Training and evaluation workflow

```
open datasets ─┐                                  ┌─ frozen test set (never uploaded)
synthetic gen ─┼─► normalise to 15 types ─► audit gate ─► train.jsonl ─► Adaption upload
Adaption adapt ┘   (prompt v2, no regex hints)     (schema, substring,   │  └─ Visualize coverage
                                                    enum, leakage)       ▼
                                                              AutoScientist run 1
                                                                         ▼
                                     eval on frozen set (6 baselines) ─► error taxonomy
                                                                         ▼
                                                    patch rows ─► run 2 ─► eval ─► GGUF Q4
                                                                         ▼
                                                    HF + Kaggle + GitHub + video
```

## 6. Constraints and limitations (stated openly)

| Constraint | Effect |
|---|---|
| 8 GB RAM, CPU-only target | 3B model at Q4 (~2 GB file [Estimate]). Several seconds per chunk [Estimate]. |
| SFT only (DPO needs ≥ 12,000 pairs) | No preference tuning in v1 |
| ~1,250 credits, no top-ups | Two training runs maximum; always use `estimate=True` |
| Synthetic training data | Real-world accuracy may be lower; the 50 hand-written test cases give an honest check |
| Python can't securely erase memory | "Shred" is best-effort |
| Undetected spans can leak | It's a risk reducer, not a guarantee; the UI says so |
| Masking can remove context the cloud AI needs | Modes trade privacy against usefulness |
