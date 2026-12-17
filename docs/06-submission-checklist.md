# ZeroLeak — Submission Checklist (submit by Thu Dec 17, 18:00)

## Required by the hackathon
- [ ] Idea description (problem, users, how it works, results table)
- [ ] **Kaggle** model link: open weights + model card
- [ ] **Hugging Face** model link: LoRA adapter + merged weights + Q4 GGUF + model card
- [ ] GitHub repo. The FAQ calls it optional, but the schedule lists the "project repository", so treat it as required.
- [ ] Social post links (a LinkedIn post also earns bonus credits)
- Deadline: **Dec 17, 11:59 PM IST**. Our target is 6 PM. You can't edit after submitting.

## Model card must contain
- [ ] Intended use / out-of-scope use / "risk reducer, not a guarantee"
- [ ] Base model + license notice (name starts with "Llama" if Llama-based [Gap G5])
- [ ] Datasets, licenses, row counts per slice, audit-gate drop counts
- [ ] Adaption loop: Adaptive Data → Visualize screenshots → AutoScientist run 1 → error analysis → run 2, plus win rate
- [ ] 6-row results table on the frozen test set (CLR, macro-F1, FP0, dummy preservation, injection, schema validity)
- [ ] Laptop telemetry measured on a named CPU (RAM peak, seconds per 200 words)
- [ ] Limitations (synthetic data, best-effort memory wipe, undetected-span risk)
- [ ] How to reproduce (commands)

## Repo must contain
- [ ] `README.md` quick start (3 commands)
- [ ] `zeroleak/` pipeline + `tests/` passing
- [ ] Eval runner + frozen test set (synthetic, safe to publish) + results JSON
- [ ] No secrets, no real personal data; ran ZeroLeak on its own README

## Demo video (2–3 min, airplane mode)
1. A messy `.env` + Hinglish email with Aadhaar/PAN + an indirect clue → Protect → highlighted spans
2. Paste the masked text into ChatGPT (online part shown separately) → copy the reply → Restore
3. Base vs ZeroLeak on the same input (miss vs catch)
4. Dummy key left alone; injection attempt still masked
5. Results table

## Final day
- [ ] Fresh clone → install → tests pass → eval reproduces the numbers
- [ ] HF + Kaggle links open while logged out
- [ ] Submit; screenshot the confirmation
