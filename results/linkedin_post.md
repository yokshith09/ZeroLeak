I built ZeroLeak — an offline privacy firewall for cloud AI.

We paste confidential text into AI tools every day: chats, emails, logs, medical notes. Each one can carry Aadhaar and PAN numbers, UPI IDs, passwords, API keys. The moment that text is sent, the exposure has already happened — and a cloud tool can't be the safeguard, because using it is the risk.

ZeroLeak runs entirely on your own machine. It finds the private spans in a piece of text, replaces each one with a reversible placeholder like «PERSON_1», and only then lets the text go to an AI. When the reply comes back, ZeroLeak restores the real values locally. Nothing sensitive ever leaves your computer.

**How it's built**
A 2B-parameter model (Qwen3.5-2B, LoRA fine-tuned) trained with Adaption AutoScientist, backed by a deterministic Python layer — checksummed ID formats, API-key patterns, policy rules — so the safety logic is auditable, not hidden inside the model. It's tuned for Indian formats too: Hinglish, Telugu-English, WhatsApp-style chats, spaced and OCR-damaged IDs.

**What the numbers say**
On a frozen 300-case synthetic benchmark, scored once: macro-F1 0.994, 0 of 251 critical items leaked, 0 of 120 clean texts wrongly flagged — up from 0.480 for the untuned base model. All in a single ~1.3GB file, CPU-only.

Then I wrote 198 real test cases by hand, without looking at the model's output first. That score came in at 0.717 — a real gap from the synthetic number, and the honest one. It also surfaced two genuine bugs, now fixed and disclosed in the project's own changelog rather than left out.

That gap between a clean benchmark and messy real text is exactly why the full evaluation is published alongside the model, not just a headline score.

Built for the Adaptive Intelligence Challenge by Adaption x HackCulture.

Model: https://huggingface.co/YOKSHITH/zeroleak
Dataset + eval: https://www.kaggle.com/models/yokshithkuchipudi/zeroleak
Code: https://github.com/yokshith09/ZeroLeak

#PrivacyByDesign #LLM #OpenSource #IndiaAI #DataPrivacy
