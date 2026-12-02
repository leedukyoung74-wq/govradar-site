# WMM quality-first model router — review stage
One shared backend for PC/mobile TOTAL MASTER and BM3. Retain existing Qwen2.5 3B.
Candidate pool: general multilingual Qwen3 4B/8B, a different-family Gemma model,
TranslateGemma 4B, Qwen2.5-Coder 7B, optional multilingual embedding model.
These are candidates only; no automatic downloads, licenses or speed guarantees.
Inspect RAM/VRAM/free disk first, test one at a time, pin exact model digest.
Use only localhost Ollama, verify cloud disabled, no external free gateways by
default. Check each model's commercial-use license and data policy before enabling.

Benchmark by task and target language (KO EN ES FR AR VI ID), using at least 30
reviewed held-out cases per task/language as an initial gate. Measure critical
errors, rubric score, peak working memory and p95 latency. Threshold 95/100 is
a provisional management score, not accuracy evidence. Test multiple variants,
adversarial inputs, source links, dates, amounts, negation and translation.
No self-graded benchmark or majority agreement substitutes for source evidence.
Store trusted benchmark metadata and exact hashes privately. Untrusted candidate
outputs must not be able to set their own review fields. Enforce access controls
in the eventual trusted runtime (not implemented here).
After two local attempts route to existing ChatGPT/Claude work queue; no API
call, credit purchase, or auto recharge. Hold high-risk research, business and
code output for independent review. No model ever receives production deploy
permissions. Reuse existing country QA, release guard, and encrypted handoff.
Do not publish from this prototype. Existing source validation, translation
review, release authorization and actual readback remain required.
Next: trusted runtime + local inventory, actual benchmark dataset, result QA
adapter, queue state persistence, private authenticated PC/mobile status UI.
