# Brief for Antigravity CLI — fix 2 real weaknesses found on the hand-written set

Read this whole file before touching code. It names exactly what to fix, what NOT
to touch, and how the fix will be checked. Do not read or edit anything under
`data/`. Do not run network commands. Edit only the files named in each task's
"Files" line, plus `docs/04-edge-cases.md` to add the new edge-case rows.

## Context (don't re-derive this, just use it)

ZeroLeak masks PII/secrets before text reaches a cloud AI. Pipeline:
`zeroleak/scanner.py` (regex+checksum, independent of the model) →
`zeroleak/model.py` (LLM, returns `[{"text","type"}]`) →
`zeroleak/filters.py` (`keep_model_span`: drops only certainly-not-private
values, never on type/shape) → `zeroleak/pipeline.py` (`_relabel`, `_extend_person`,
`_extend_secret`, `_name_followups` post-process the merged spans, then `merge()`).

**Invariant that must never break:** a wrong *type* must never cause a leak.
All types stay masked in STRICT mode (used for eval) and GOV_ID/FINANCIAL_ID/
CREDENTIAL/API_SECRET are all CRITICAL risk, masked in every policy mode. So a
fix that *relabels* a span to a different type, without ever *dropping* it, is
always safe — that's the shape every fix below must take.

**Baselines you must not regress** (run `python -m pytest -q` — 63/63 pass today,
and the eval commands below — see "Validation" section):
- Dev (`data/dev/`, 360 cases): macro-F1 0.970, critical leak 0, clean FP 0.
- Frozen test (`data/test/test_id.jsonl` + `test_ood.jsonl` + `test_adversarial.jsonl`
  + `test_clean.jsonl`, 300 cases — **note:** `data/test/test_handwritten.jsonl`
  lives in the same folder but must be evaluated separately, never globbed
  together with the other 4): macro-F1 0.994, 0/251 critical leaked, 0/120 clean FP.
- Hand-written set (`data/test/test_handwritten.jsonl`, 198 cases, evaluate from a
  copy in its own folder): macro-F1 0.717, critical leak 3/75 (4.0%), clean FP 0/59.

---

## Task 1: PRIVATE_DATE recall is 0.60 on the hand-written set — fix this

**Root cause:** the regex scanner has no pattern at all for dates written in
prose/label form. Only the model catches these, and it misses most of them.
Confirmed misses (real cases from `data/test/test_handwritten.jsonl`, found via
`zeroleak/pipeline.protect`):

| Text the date appeared in | Missed date |
|---|---|
| `...RSVP by Friday. All, the offsite will be held on 18 March 2027 at...` | `18 March 2027` |
| `we're shifting to Plot 18, Sector 45, Gurugram 122003 on March 2, 2027` | `March 2, 2027` |
| `Please initiate background verification for Ritika Sen joining on January 12, 2027.` | `January 12, 2027` |
| `...is pleased to revise your annual fixed compensation to ₹22,00,000, effective April 1, 2027.` | `April 1, 2027` |
| `We need signed copies back before December 28, 2026.` | `December 28, 2026` |
| `My joining date has moved to 2027-01-12.` | `2027-01-12` |
| `Since increasing Escitalopram to 15mg on December 4, 2026, I've had...` (model typed this `09/29` style short date correctly elsewhere but missed this one) | `December 4, 2026` |

**What to add:** a new regex in `zeroleak/scanner.py`'s `_SIMPLE` list (or its own
loop in `scan()`, matching the existing style), type `PRIVATE_DATE`, covering:
- `D[D] Month YYYY` and `Month D[D], YYYY` (e.g. `18 March 2027`, `March 2, 2027`,
  `January 12, 2027`) — full month names, case-insensitive.
- ISO `YYYY-MM-DD` (e.g. `2027-01-12`).

**Do not** match a bare `DD/MM/YYYY` or `DD-MM-YYYY` numeric date here — that's
already a known clean-FP risk zone (`test_db_uri_password_containing_at_sign`-style
dates like `12/03/24` appear in chat timestamps and must stay unmasked unless
they're a real private date; the existing `_NOT_A_PRIVATE_DATE` filter in
`zeroleak/filters.py` already excludes chat-timestamp-shaped dates from the
*model's* PRIVATE_DATE output — don't duplicate or fight that logic). Stick to
the two formats above, which are unambiguous.

**Files:** `zeroleak/scanner.py` (add the pattern + wire it into `scan()`),
`tests/test_edge_cases.py` (new test, see below), `docs/04-edge-cases.md` (new
row under section C, next ID after C10).

**Required unit test** (add near `test_spaced_pan_label` style, before
`if __name__ == "__main__":`):
```python
def test_written_date_formats():
    for text, date in [
        ("the offsite will be held on 18 March 2027 at the venue", "18 March 2027"),
        ("we're shifting to Plot 18 on March 2, 2027", "March 2, 2027"),
        ("joining on January 12, 2027.", "January 12, 2027"),
        ("my joining date has moved to 2027-01-12.", "2027-01-12"),
    ]:
        assert (date, "PRIVATE_DATE") in found(text), text
    # must not regress: chat timestamps and bare numeric dates stay unmasked here
    assert not found("12/03/24, 19:05 - Ravi K: ok", "PRIVATE_DATE")
```

**Validation:** after this change, `python -m pytest -q` must still be 63+/63 (new
test added, nothing removed). Re-run dev (`data/dev/`) — clean FP must stay 0,
since dev has plenty of version numbers, IPs, ports, and other numeric strings
that must NOT start matching your date regex.

---

## Task 2: GOV_ID precision is 0.52 on the hand-written set — fix this

**Root cause:** the *model* over-applies the GOV_ID label to ID-like strings that
are not any real Indian government ID. Recall is already 1.0 (every real GOV_ID
is found) — this is purely a mistyping problem, not a miss. Confirmed real
over-labeled cases (model typed GOV_ID; true gold type in parens):

| Value the model typed GOV_ID | True type |
|---|---|
| `smishra_fin` | USERNAME |
| `98492 31045` | PHONE |
| `E-78421` | ORG_PRIVATE |
| `MRN-458921`, `MRN-672134`, `MRN-550281` | MEDICAL_PHI |
| `HID-998877`, `HL-99887766`, `HSP-44092` | MEDICAL_PHI |
| `MED-CASE-7319`, `CLINIC-2048`, `LAB-883104`, `POL-702991`, `RX-391720`, `OP-620731` | MEDICAL_PHI |

**The fix (mirrors the existing `_relabel` in `zeroleak/pipeline.py`, just the
other direction):** `_relabel` currently only *raises* a span to GOV_ID when its
text, with spaces/dots/hyphens stripped, matches a PAN or GSTIN shape (the
`_GOV_SHAPES` regex list). Add the inverse: if the model (not the regex scanner —
`s.source == "model"`) typed a span GOV_ID but its text does **not** match any of
the three real Indian ID shapes — Aadhaar (12 digits, optionally spaced/hyphened),
PAN, or GSTIN — **demote it to `FINANCIAL_ID`**, not drop it. FINANCIAL_ID is
also CRITICAL risk, so this never changes what gets masked in any policy mode —
it only fixes the reported type. Do **not** try to guess a more specific type
(USERNAME vs MEDICAL_PHI vs ORG_PRIVATE) from context — that's a much harder,
overfit-prone problem; demoting to the other CRITICAL type is the safe, narrow
fix. Spans the *regex scanner* already typed GOV_ID must be left alone (they
already passed a real shape check in `scan()` — this fix is model-output-only).

**Files:** `zeroleak/pipeline.py` (extend or add alongside `_relabel`),
`tests/test_edge_cases.py` (new test), `docs/04-edge-cases.md` (new row).

**Required unit test:**
```python
def test_gov_id_demoted_when_shape_does_not_match():
    for text, val in [
        ("account owner smishra_fin was unlocked", "smishra_fin"),
        ("lab report for MRN-458921: creatinine 1.4", "MRN-458921"),
        ("reachable at 98492 31045 for a callback", "98492 31045"),
    ]:
        r = protect(text, model=lambda c: [{"text": val, "type": "GOV_ID"}])
        assert [s.type for s in r.spans] == ["FINANCIAL_ID"], (text, r.spans)
    # real GOV_ID shapes must still come through as GOV_ID, model or regex
    r = protect("PAN ABCPE1234F on file", model=lambda c: [{"text": "ABCPE1234F", "type": "GOV_ID"}])
    assert [s.type for s in r.spans] == ["GOV_ID"]
```

**Validation:** `python -m pytest -q` still fully green. Re-run dev and the
frozen 300-case test — their GOV_ID precision/recall must stay unchanged (1.0/1.0
range they're already at), since none of their GOV_ID spans should hit this new
demotion path.

---

## Do NOT touch: the other 3 "critical misses" on the hand-written set (4.0%)

These were investigated already (see `results/CHANGELOG.md`, "2026-12-17 (cont.)
— Hand-written real-world test set") and are **not bugs**:

1. `card_last8=4111-XXXX-9082-3314` — the writer had already partially redacted
   this card with literal `X`s before we ever saw it. There is no real value left
   to leak. Leave the `_CARD` regex's digit-count requirements alone.
2. `ghp_a1b2c3d4e5f6g7h8i9j0` — only 20 chars after the prefix. Real GitHub
   `ghp_` tokens are always ≥36 chars; the regex's `{36,}` minimum is there
   *specifically* to avoid false-positives on short strings that happen to start
   with `ghp_`. **Do not lower this minimum** — that would increase false
   positives on real text (code identifiers, commit messages) far more than it
   would help.
3. `sk_test_FAKE7xQ2mN8pL4vR` — contains the literal substring `fake`, and
   `is_dummy()` in `zeroleak/scanner.py` is *designed* to skip any value
   containing `example`/`sample`/`placeholder`/`dummy`/`fake` — the same rule
   that correctly skips `YOUR_API_KEY_HERE`. **Do not remove `"fake"` from
   `_DUMMY_MARKERS`** without first checking whether to tighten it to a
   word-boundary match instead (current: `any(m in v for m in _DUMMY_MARKERS)`,
   a bare substring check, so `"fake"` matches anywhere, including inside a
   real-looking token). If you want to improve this safely: require the marker
   to appear at a word boundary (e.g. `\bfake\b` style) for the *weaker* markers
   (`"fake"`, `"dummy"`, `"sample"`) while leaving the strong, unambiguous
   markers (`"example"`, `"your_"`, `"xxx"`, `"***"`, `"placeholder"`,
   `"changeme"`) as plain substring checks — but this is optional, lower
   priority than Tasks 1 and 2, and needs its own test showing a real key
   containing "fake" mid-token (not as a whole word) still gets masked, e.g.
   `sk_live_xxfakexx12345678901234` should NOT be treated as dummy once tightened.
   If you attempt this, add it as **Task 3** with its own test and do not let it
   touch Tasks 1/2's files unnecessarily.

## Final validation protocol (do this before reporting done)

1. `python -m pytest -q` — must show more passing tests than before (63 → 65+),
   zero failures.
2. Re-run dev and the frozen 300-case test (exclude `test_handwritten.jsonl` from
   the glob — copy the 4 original files to a scratch folder if needed, same as
   described in `docs/05-data-and-eval.md`'s eval-sets table). Report the before/
   after macro-F1, critical leak rate, and clean FP rate for both — they must be
   unchanged or better, never worse.
3. Re-run the hand-written set (`data/test/test_handwritten.jsonl`, from its own
   folder copy) with the cached model outputs already in
   `C:/Users/yoksh_hr8124k/AppData/Local/Temp/claude/s/537346268397/scratchpad/cache_handwritten.json`
   if that file still exists (reuse it — it avoids re-running the model, which is
   slow on this machine's connection/CPU). Report PRIVATE_DATE recall and
   GOV_ID precision before/after.
4. Do not touch `results/CHANGELOG.md`, `results/REPORT.md`, or `MODEL_CARD.md`
   yourself — report the before/after numbers back in your final summary and the
   session will record them.
