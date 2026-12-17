I built ZeroLeak: a small offline model that hides your private data before it reaches a cloud AI.

We paste chats, emails, logs and medical notes into AI tools every day — full of Aadhaar and PAN numbers, UPI IDs, passwords and names. ZeroLeak runs on your laptop. It swaps each private value for a placeholder like «PERSON_1» before the text leaves your machine, then puts the real values back into the AI's reply. Your data never leaves your computer.

How it works:
• A 2B-parameter model (Qwen3.5-2B, LoRA fine-tune), trained with Adaption AutoScientist
• Plus deterministic checks: checksums for Aadhaar and cards, PAN/GSTIN shapes, API-key patterns — in Python, not the model, so the policy is auditable
• Indian formats: Hinglish, Telugu-English, WhatsApp-style chats, spaced and OCR-damaged IDs

Results on a frozen 300-case synthetic test set, run once, one compressed 1.3GB file, CPU only:
• 0 of 251 critical items leaked (95% upper bound ≈ 1.2%)
• 0 of 120 clean texts wrongly masked
• macro-F1 0.994, up from 0.480 for the base model

Then I wrote 198 real test cases by hand — clean text, chats, emails, dev logs, medical notes — without looking at the model's output first. The real-world score was 0.717, well below the synthetic number. That run caught 2 genuine bugs (a database password with an "@" in it, and a type of secret key the scanner didn't recognize yet), which are now fixed and disclosed in the project's own changelog.

That gap between synthetic and real-world numbers is the whole point of publishing the eval, not just the model.

Built for the Adaptive Intelligence Challenge by Adaption x HackCulture.
Model: [HF link]
Dataset + eval: [Kaggle link]
Code: [GitHub link]

#PrivacyByDesign #LLM #OpenSource #IndiaAI #DataPrivacy
