# ZeroLeak — Project Rules

Hackathon: Adaptive Intelligence Challenge (Adaption × HackCulture). Submit by **Thu Dec 17, 18:00** (hard deadline 23:59, no edits after submitting).
Source of truth: `docs/02-zeroleak-spec-v2.md`. Edge cases: `docs/04-edge-cases.md`. Architecture: `docs/03-architecture.md`.

## Integrity rules (non-negotiable)
1. **Cite only what we verified or measured.** Every external claim needs a link; every number comes from our eval runs. Unknowns are tagged `[Gap]`.
2. **The test set is frozen** once created (`data/test/`). Never train on it, never tune prompts against it, never upload it to Adaption. Any change → new version + note in the changelog.
3. **No real personal data or live secrets** anywhere in the repo, datasets or demo. Use synthetic values (valid checksums are fine; they belong to nobody we know). Fictional people, companies and brands.
4. **Never log input text.** Reports carry types, offsets and counts, never values.
5. **No "100%" or "zero leak" claims.** Report measured rates with N.

## Engineering rules
- Python 3.12, standard library first. New dependency only with a reason in the PR/commit.
- Deterministic stages (scanner, align, vault) need a unit test for every edge case in `04-edge-cases.md` marked **T**.
- The model is optional at runtime: if it's unavailable, run regex-only and say so.
- Masking is always by character offsets, never global `str.replace`.
- The policy filter lives in Python (`zeroleak/taxonomy.py`), not in the model.

## Secrets hygiene
- `ADAPTION_API_KEY` and `HF_TOKEN` live only in environment variables. `.env` files are git-ignored.
- Before any upload (HF, Kaggle, GitHub), run `python -m zeroleak.cli protect` on README/model card drafts as a self-check.

## Run
```
python -m pytest -q            # or: python tests/test_edge_cases.py
python -m zeroleak.cli protect --mode BALANCED < input.txt
```
