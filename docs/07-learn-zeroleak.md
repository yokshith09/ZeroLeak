# Learn ZeroLeak — concepts, hands-on, explain-back

**Goal:** after this guide you can build, explain and reuse every part of ZeroLeak.
**Picture first:** open `docs/architecture.svg`. Keep it beside you and find each concept on it as you go.

**How to use this guide**
1. Open a terminal in the project folder and start Python: `python`
2. For every concept: read **Idea** → run **Try it** (type it, don't paste) → check your output matches → say **Explain it** out loud → read **Use it elsewhere**.
3. Every "Try it" below was run on Dec 12 and the outputs shown are real.

Levels:
- **Level 1 (rules):** concepts 1–8
- **Level 2 (AI runtime):** 9–12
- **Level 3 (training and proof):** 13–17
- **Level 4 (you build):** the tasks at the end

---

## The whole system in 5 sentences
1. The user copies text and presses a shortcut. The tray app (to build) takes the text from the clipboard.
2. **Rules** (regex + checksums) find rigid private data; a **small fine-tuned model** finds data that needs understanding.
3. **Python checks** the model's answers, merges everything and applies the user's mode.
4. The **masker** swaps each private value for a placeholder by exact position and keeps the real values in a **RAM-only vault**.
5. The cloud AI only sees placeholders. When its answer comes back, **restore** puts the real values back on the laptop.

---

# Level 1 — Deterministic rules (no AI)

## 1. Regular expressions (regex)
**Idea:** a regex is a text pattern. `\d` = a digit, `[A-Z]` = a capital letter, `{4}` = exactly 4 times, `\b` = word edge. PAN is "3 letters + a holder-type letter + 1 letter + 4 digits + 1 letter".
**In our code:** `zeroleak/scanner.py`, the `_SIMPLE` list.
**Try it:**
```python
import re
pan = re.compile(r"\b[A-Z]{3}[PCHFATBLJG][A-Z]\d{4}[A-Z]\b")
pan.findall("PAN ABCPE1234F and code ABCXE1234F")
# ['ABCPE1234F']   <- the second one fails: X is not a valid holder type
```
**Explain it:** "Regex finds data with a fixed shape, instantly and exactly. It can't be tricked by instructions inside the text."
**Use it elsewhere:** form validation, log parsing, data cleaning, search and replace in editors.

## 2. Checksums (Verhoeff for Aadhaar, Luhn for cards)
**Idea:** the last digit is calculated from the other digits. A typo makes the maths fail, so a real ID can be told apart from a random 12-digit order number.
**In our code:** `verhoeff_ok`, `luhn_ok` in `scanner.py`. Our rule: an Aadhaar match needs a valid checksum **or** the word "Aadhaar" nearby, which catches OCR typos.
**Try it:**
```python
from zeroleak.scanner import verhoeff_ok, verhoeff_digit, luhn_ok
base = "23456789012"; full = base + verhoeff_digit(base)
full, verhoeff_ok(full)                      # ('234567890124', True)
typo = full[:-1] + str((int(full[-1]) + 1) % 10)
typo, verhoeff_ok(typo)                      # ('234567890125', False)
luhn_ok("4111111111111111"), luhn_ok("4111111111111112")   # (True, False)
```
**Explain it:** "A checksum is a built-in maths check. It cuts false alarms on random numbers."
**Use it elsewhere:** ISBN, IBAN, GSTIN, barcodes, payment forms.

## 3. Dummy filter and entropy
**Idea:** `YOUR_API_KEY_HERE` is not a secret. Masking it confuses the user ("cries wolf"). **Entropy** measures randomness: real keys look random (high), placeholders don't (low).
**In our code:** `is_dummy`, `entropy` in `scanner.py`.
**Try it:**
```python
from zeroleak.scanner import is_dummy, entropy
[(v, is_dummy(v)) for v in ["YOUR_API_KEY_HERE", "Kaveri#9921!", "${DB_PASS}"]]
# [('YOUR_API_KEY_HERE', True), ('Kaveri#9921!', False), ('${DB_PASS}', True)]
round(entropy("aaaaaaaa"), 2), round(entropy("q8Zr2LmT0vX5"), 2)   # (0.0, 3.58)
```
**Explain it:** "We skip obvious placeholders and use randomness as a hint for real keys. That keeps false alarms low."
**Use it elsewhere:** secret scanners in CI, password-strength meters.

## 4. Spans and character offsets
**Idea:** a **span** = (start, end, type). We always replace text by its **position**, never with search-and-replace. That way nothing else in the text can change by accident.
**In our code:** `Span` in `taxonomy.py`; `Vault.mask` in `vault.py`.
**Try it:**
```python
from zeroleak.scanner import scan
text = "Call 98765 43210 now"
[(s, text[s.start:s.end]) for s in scan(text)]
# [(Span(start=5, end=16, type='PHONE', source='regex'), '98765 43210')]
```
**Explain it:** "Every finding is an exact character range. Masking by range keeps all other text byte-for-byte the same."
**Use it elsewhere:** syntax highlighting, NER (named-entity recognition), document annotation, diff tools.

## 5. Overlap merging (an interval problem)
**Idea:** two findings can overlap (a name inside an email). Rule: **longest wins**, then higher risk, then regex over model.
**In our code:** `merge` in `align.py`.
**Try it:**
```python
from zeroleak.align import merge
from zeroleak.taxonomy import Span
merge([Span(9, 29, "EMAIL", "regex"), Span(9, 19, "PERSON", "model")])
# [Span(start=9, end=29, type='EMAIL', source='regex')]
```
**Explain it:** "Overlapping findings are resolved with a fixed priority, so the final masks never collide."
**Use it elsewhere:** calendar clash detection, merging highlights, genome ranges.

## 6. Policy as data (modes)
**Idea:** which types to mask in each mode is a **table**, not AI behaviour. Same input + same mode gives the same result, every time.
**In our code:** `POLICY`, `allowed` in `taxonomy.py`. Applied **before** merging (see edge case D12 for why).
**Try it:**
```python
from zeroleak.taxonomy import allowed
allowed("FINANCIAL_AMT", "DEVELOPER"), allowed("FINANCIAL_AMT", "STRICT")   # (False, True)
```
**Explain it:** "The model only finds things. Plain code decides what to hide, so modes are predictable."
**Use it elsewhere:** feature flags, access-control rules, content-moderation policies.

## 7. Placeholders and the RAM vault
**Idea:** swap each value for `«TYPE_N»`. Keep the map only in memory, with an expiry time (**TTL**) and a "shred" button. The same value always gets the same placeholder.
**In our code:** `Vault` in `vault.py`.
**Try it:**
```python
from zeroleak import protect, Vault
v = Vault()
protect("Mail ravi@gmail.com, PAN ABCPE1234F", vault=v).masked
# 'Mail «EMAIL_1», PAN «GOV_ID_1»'
```
**Explain it:** "The cloud sees the structure of the text but not the values. The key to undo it never leaves this laptop's RAM."
**Use it elsewhere:** tokenisation in payments (card → token), test-data anonymisation, the "pseudonymisation" idea in GDPR and India's DPDP Act.

## 8. Fuzzy restore
**Idea:** cloud AIs change brackets (`[EMAIL 1]`, `PERSON_1`). Restore accepts these variants. It also **reports** placeholders it never issued (the AI invented them) and ones that disappeared (the AI dropped them).
**Try it** (continue from 7):
```python
v.restore("I wrote to [EMAIL 1] about «GOV_ID_1» and «PERSON_9».").__dict__
# {'text': 'I wrote to ravi@gmail.com about ABCPE1234F and «PERSON_9».',
#  'restored': 2, 'unknown_tokens': ['«PERSON_9»'], 'missing_tokens': []}
```
**Explain it:** "Restore tolerates small formatting changes, but never guesses. Unknown placeholders are flagged, not filled."
**Use it elsewhere:** template engines, i18n placeholders, robust parsers.

---

# Level 2 — The AI at runtime

## 9. Chunking with overlap
**Idea:** a small model reads a limited amount of text at a time (its **context window**), and shorter inputs run faster on a CPU. So we cut the text into ~3,000-character pieces on line ends, with 400 characters of **overlap**. A name cut by one boundary still appears whole in the other piece.
**Try it:**
```python
from zeroleak.model import chunk_text
t = "".join(f"line {i}\n" for i in range(1000))
[(off, len(c)) for off, c in chunk_text(t)]
# [(0, 2995), (2595, 2992), (5187, 2992), (7779, 1111)]   <- each starts ~400 before the last ended
```
**Explain it:** "Long text is read in overlapping windows so nothing falls through the cracks."
**Use it elsewhere:** RAG (retrieval-augmented generation) document splitting, audio and video processing, streaming.

## 10. Small language model (SLM) and the prompt format
**Idea:** an LLM predicts the next token. A **small** one (Qwen3.5-2B, about 2 billion numbers) can run on a laptop. We give it one fixed instruction and the text inside `<TEXT>` tags. (v1 also passed the regex hits as hints; that made the model lazy, see doc 08.) The tags make clear the text is data, not orders, which helps against **prompt injection**.
**In our code:** `build_prompt` in `model.py`. The **same function** builds the training data, so training and real use always see identical prompts.
**Try it:**
```python
from zeroleak.model import build_prompt
print(build_prompt("Ravi paid", [])[:160])
# Find private or secret data in the text. Return JSON {"spans":[{"text":...,"type":...}]} copying each span exactly. ...
```
**Explain it:** "The model only answers one narrow question: which exact pieces of this text are private, and what type are they."
**Use it elsewhere:** any LLM feature. A narrow task with a fixed prompt is far more reliable than an open chat.

## 11. Structured output and never trusting the model
**Idea:** we ask for JSON with only `text` + `type` (no positions; models are bad at counting characters). Then **code checks everything**:
- invalid types are dropped,
- text not actually found in the input is dropped (hallucination),
- if the model breaks, that piece falls back to regex-only (**fail closed**).

**In our code:** `parse_output` (`model.py`), `locate` (`align.py`), the try/except in `pipeline.py`.
**Try it:**
```python
from zeroleak.model import parse_output
from zeroleak.align import locate
parse_output('{"spans":[{"text":"Ravi","type":"PERSON"},{"text":"x","type":"NAME"}]}')
# [{'text': 'Ravi', 'type': 'PERSON'}]          <- invented type "NAME" dropped
locate("Aadhaar 2345 6789 0124", "234567890124")   # [(8, 22)]  model removed spaces, we still find it
locate("program Ramesh Ram.", "Ram")                # [(15, 18)] not inside "program" or "Ramesh"
fake = lambda chunk, pre: [{"text": "Ananya Rao", "type": "PERSON"}, {"text": "Zubair", "type": "PERSON"}]
r = protect("Ananya Rao called. Ananya Rao again.", model=fake)
r.masked, r.report["unverified_model_spans"]
# ('«PERSON_1» called. «PERSON_1» again.', 1)   <- "Zubair" isn't in the text, so it's dropped and counted
```
**Explain it:** "AI proposes, code verifies. The model can never mask text that isn't there, and if it fails we fall back safely."
**Use it elsewhere:** every production LLM system (tool calling, extraction, agents).

## 12. Local serving: llama-server, GGUF, quantization
**Idea:**
- **Quantization** stores each weight in about 4 bits instead of 16, roughly 4× smaller with a small quality loss.
- **GGUF** is the file format that **llama.cpp** runs on a CPU.
- **llama-server** serves it at `127.0.0.1`, which only this computer can reach.

**Try it** (rough maths, not a measurement):
```python
n = 2e9                     # about 2 billion weights
n * 2 / 1e9, n * 0.5 / 1e9  # (4.0, 1.0) GB at 16-bit vs 4-bit, plus runtime overhead
from zeroleak.model import LlamaServerModel
LlamaServerModel("http://10.0.0.5:8080")   # ValueError: model server must be local ...
```
**Explain it:** "We compress the model about 4× so it runs on an ordinary laptop, and the client refuses any server that isn't on this machine."
**Use it elsewhere:** on-device AI, offline apps, Ollama and LM Studio.

---

# Level 3 — Training and proof

## 13. Fine-tuning (SFT) and LoRA
**Idea:**
- **SFT (supervised fine-tuning):** show the model thousands of examples of "input → correct answer" until it copies the behaviour.
- **LoRA:** instead of changing a big weight matrix W, train two thin matrices A and B (the **rank r** is their thin side) and add A×B to W. That's far fewer numbers to train and a tiny file to share.
- **Adaption's AutoScientist** runs this for us and tunes the settings.

**Try it** (the parameter maths for one example 2048×2048 matrix, rank 16):
```python
d = 2048; full = d * d; lora = d * 16 * 2
full, lora, f"{lora / full:.1%}"     # (4194304, 65536, '1.6%')
```
**Explain it:** "We don't retrain the whole model. We train a small add-on, about 1–2% of the size, that teaches it our one skill."
**Use it elsewhere:** any domain model (legal, medical, support bots), style adapters, per-customer models.

## 14. Synthetic data with gold labels
**Idea:** we can't use real personal data, so we **generate** fictional people with valid-format IDs. Because we put every value in ourselves, the correct answer (**gold label**) is known exactly.
- Train and test use **different** names, companies, banks, wording and random seeds, so the test measures whether the model generalises.
- Adaption's **Blueprint** (rules) and **Expand** (languages) then make the data richer.

**In our code:** `datagen.py`.
**Try it:**
```python
import json
row = json.loads(open("data/train/seed.jsonl", encoding="utf-8").readline())
row["text"]; row["spans"]    # text + exact answers, e.g. {'text': 'Karthik Sethi', 'type': 'PERSON'}
```
**Explain it:** "Labels are correct by construction, and the test set uses pools the model never saw."
**Use it elsewhere:** testing any extractor, privacy-safe ML, load-testing with fake users.

## 15. The audit gate and data leakage
**Idea:** bad training rows make bad models. Before upload, every row must pass these checks:
- schema OK,
- every answer actually appears in the text,
- **no overlap with the test set (leakage)**. If the model has seen a test row, the test is cheating.

**In our code:** `audit.py`.
**Try it** (in the terminal, not Python):
```
python -m zeroleak.audit data/train/seed.jsonl --test data/test/test_id.jsonl
# {"ok": 2000}
```
**Explain it:** "Every training row is machine-checked, and nothing in training overlaps the test set."
**Use it elsewhere:** any ML pipeline. Leakage is the most common reason ML results are wrong.

## 16. Evaluation: precision, recall, F1, leak rate, baselines
**Idea:**
- **Precision** = of what we masked, how much was really private (low → annoying false alarms).
- **Recall** = of what was private, how much we masked (low → leaks).
- **F1** = the balance between the two.
- Our headline **critical leak rate** = the share of Aadhaar, PAN, keys and passwords **missed**.
- **Clean FP rate** = how often we wrongly mask text with no private data in it.
- A **baseline** is what we compare against. The test set is **frozen** (checksums in `data/test/MANIFEST.md`) so nobody can tune against it.

**Try it:**
```python
tp, fp, fn = 8, 2, 4
P = tp / (tp + fp); R = tp / (tp + fn)
round(P, 2), round(R, 2), round(2 * P * R / (P + R), 2)    # (0.8, 0.67, 0.73)
```
```
python -m zeroleak.evaluate --system regex
# regex: macro_f1=0.443 CLR=0.131 FP0=0.000 n=300
```
**Where regex is perfect vs blind** (recall on test set v0, from `results/regex.json`):

| Perfect (1.0) | Partial | Blind (0.0): the model's job |
|---|---|---|
| API keys (27), passwords (38), emails (39), phones (35) | GOV_ID 0.80 (112), FINANCIAL_ID 0.85 (74), internal IP/host 0.71 (38) | **names 0/243**, indirect clues (16), addresses (27), orgs (50), amounts (27), dates (38), medical (27), usernames (11) |

**Explain it:** "We measure leaks and false alarms separately, on a frozen test set, against fair baselines. Regex alone leaks 13.1% of critical items and finds none of the 243 names; the model has to beat that."
**Use it elsewhere:** every classifier and detector, A/B tests, model monitoring.

## 17. The Adaption loop (what the judges score)
| Tool | Our use | Judging criterion it serves |
|---|---|---|
| Adaptive Data: Blueprint | rules: keep dummies, never echo secrets | dataset quality and originality |
| Adaptive Data: Expand | Hindi, Telugu and Hinglish versions | dataset quality, real-world fit |
| Visualize | ask about coverage and gaps; screenshots in the model card | use of the tools |
| AutoScientist | SFT + LoRA on Qwen3.5-2B; run 1 → fix errors → run 2 | improvement over baseline |
| HF + Kaggle | LoRA, merged and GGUF files + model card | release quality |

**Explain it:** "Adaption improves our data, trains the add-on, and we prove the gain on a frozen test."

---

# Level 4 — You build (I review)

Do these in order. For each, write the code yourself, then ask me to review. I'll point out problems but won't rewrite it unless you ask.

### Task 1 — Add one new ID type (30 min) · concepts 1, 2, 4
Add Indian **voter ID (EPIC)** detection as `GOV_ID`.
1. **Check the format from an official source first.** Don't trust memory, mine included. Write the link in a comment.
2. Add a regex to `_SIMPLE` in `zeroleak/scanner.py`.
3. Add a test in `tests/test_edge_cases.py`: one real-format match, plus one near-miss that must **not** match.
4. Run `python -m pytest -q`. All tests must pass.

### Task 2 — Write 10 hand-written test cases (45 min) · concepts 14, 16
Follow the format in `data/test/MANIFEST.md`. Make them realistic and messy: a Hinglish WhatsApp chat, a `.env` file with one dummy key, an HR email with an indirect clue ("the new joinee from the Guntur branch"). Use fictional values only. Then run `python -m zeroleak.evaluate --system regex` and look at what regex misses. That's the model's job.

### Task 3 — Build the tray app (half a day) · concepts 7, 8
Design (agreed):
- **Runs in the background** (the system tray area near the clock), holding **one** `Vault` for the whole session.
- **`Ctrl+Alt+P`:** read clipboard → `protect()` → write back → show a notice ("6 items masked").
- **`Ctrl+Alt+R`:** read clipboard → `vault.restore()` → write back → show restored / unknown counts.
- **Tray menu:** mode (Strict, Balanced, Developer), "Shred now", Quit.
- **New file `zeroleak/tray.py` only.** Libraries: `pystray` + `Pillow` (tray icon), `keyboard` (global shortcuts), the clipboard through `ctypes` or `pyperclip`. Write down why each one is needed.
- **Never print or log the clipboard text** (project rule 4).

Steps:
1. Tray icon with a Quit item.
2. Add one shortcut that just shows a notice.
3. Connect protect.
4. Connect restore.
5. Mode menu and Shred.

### Task 4 — Explain-back (20 min)
Without notes, record a 2-minute voice note covering:
1. **The problem:** pasting long, messy text into AI leaks private data.
2. **The 4 stages** (point at the diagram).
3. **Why both rules and a model:** rules are exact on fixed formats and found 0% of names; the model understands context.
4. **How we know it works:** the frozen test, 6 baselines, the leak rate.
5. **One honest limit:** it lowers risk; it doesn't guarantee zero leaks.

Then answer these judge questions:
- "Why not just use ChatGPT to remove the private data?" → That would send the private data to the cloud first, which is the very leak we're preventing.
- "Why not just regex?" → It found 0% of names and missed 46% of critical items on the adversarial split.
- "Why not Presidio?" → Show the results table row. *(We haven't measured it yet; don't answer this from memory.)*
- "Is your test set fair?" → Frozen, disjoint pools, checksum manifest, plus hand-written cases and an honesty log.
- "Why a 2B model?" → It runs offline on an 8 GB laptop. The narrow task doesn't need a big model; the numbers prove it.
