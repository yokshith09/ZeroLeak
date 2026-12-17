# Submission text (for the HackCulture form)

## Idea description (paste-ready)

**ZeroLeak — an offline privacy firewall for text going into cloud AI**

People paste confidential text into cloud AI tools every day — contracts, payslips,
`.env` files, logs, customer emails, Aadhaar/PAN scans. Once that text is sent, the
leak has already happened, and cloud AI itself can't be the fix, because using it
*is* the leak.

ZeroLeak is a small model (Qwen3.5-2B, LoRA fine-tuned) plus a deterministic Python
pipeline that runs entirely offline on a normal laptop. It finds personal data and
secrets, swaps them for reversible placeholders (`«PERSON_1»`) before the text
leaves the machine, then restores the real values in the AI's reply.

Built with Adaption AutoScientist (training, 3 iterations across runs) and Adaptive
Data (translating/localizing training rows into Hindi, Telugu, and Indian-English).

**Results, measured once on a frozen 300-case synthetic test set:**
- macro-F1 0.994 (up from 0.480 for the base model)
- 0 of 251 critical items (IDs, passwords, API keys) leaked
- 0 of 120 clean texts wrongly masked

**Then the honest number:** 198 hand-written real-world test cases, written without
looking at the model's output, scored 0.717 — far below the synthetic number. That
gap, and two real bugs it caught, are documented in the project's own changelog
rather than hidden. No "100%" or "zero leak" claim is made anywhere.

## Links
- Hugging Face: https://huggingface.co/YOKSHITH/zeroleak
- Kaggle: https://www.kaggle.com/models/yokshithkuchipudi/zeroleak
- GitHub (code, full eval history, tests): https://github.com/yokshith09/ZeroLeak

## Optional social link
LinkedIn post draft: `results/linkedin_post.md` (fill in the three links above before posting)
