# Protocol record

Before replay, freeze the split and use real observations, one call per needed tier/task. Hold generation tasks distinct from safety and cache controls. Grading decisions are made public because the tasks share templates and are sensitive to format.

- The fast tier produced verbose arithmetic answers despite the explicit numeric-only instruction. Keep strict full-number grading. This measures contract compliance as well as arithmetic.
- The specialist often surrounds usable code with prose. After inspecting early captures, accept exactly one fenced block and a single-column SELECT * for the one-column schema. Report executable correctness, not format compliance. This is an exploratory grader change informed by eval examples. Future confirmation requires a fresh held-out set. No prompt edits or router fitting on evaluation outputs.
- Code execution means interpreting a tiny arithmetic AST or translating a whitelisted SELECT into a relational operation. Raw generated text never runs in the host interpreter or a SQL engine. More general equivalent solutions can fail.
- No reruns to select preferable outputs. Retain cold starts. Serial HTTP time is an observation, not a production SLO.

## Audit trail

Local capture used the system Python 3.11.9 standard library. Replay used the locked 3.12 backend environment. See [hardware](../../reports/hardware.json) for model digests and Ollama build. A status check during generation placed R1 and Llama fully on the RTX 3090. The serial run used seed 42, temperature zero, a 256-token output cap, think=false and a structured format constraint only for JSON. This older Ollama build still emitted reasoning tokens. We removed tagged reasoning before grading and counted every billed token. Cold starts, machine contention and model loading order confound timing comparisons. The 24 specialist observations cover only code because the fixed dispatch rule never routes other tasks there.

The fixed eval SHA-256 remained 81e4b9247e2d3517f5bbe89b454bcd3bbb43d7bf6114b105b05e2167cbd529a2. Checking seeds alongside queries revealed one dev cache request matching an eval seed (2400). Changing it to 24000 matched an eval query. We replaced the operand with 240000 and recaptured that unused dev request. The extended disjointness test now passes. No cache or safety cases enter the 114 training labels. Two early dev van examples had fewer crates than a full first load. We corrected their premises to 43 and 46 crates, recaptured them and refit. The 39/114 pass count and aggregate report SHA-256 remained unchanged. No held-out van example had this defect. Template reuse and the numeric range shift remain threats to generalization.

MiniLM revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 ran on CPU. Raw cosine alone accepted 12 of 12 changed operands even at 0.97. Numeric constraints eliminated these errors in this narrow sample. Only 12 near misses makes zero errors weak evidence. With independent identical Bernoulli trials, the one-sided 95% exact upper bound would be 1 − 0.05^(1/12), about 22%. Shared templates further weaken that assumption.

## Interpret the failures

- JSON-102 was classified as billing by both generalists despite a lockout. Its schema is valid. Shape checks cannot detect the wrong topic.
- Code-108 includes the right SQL followed by an incompatible DISTINCT alternative. The verifier declines to choose between two fenced blocks.
- All 24 R1 math and 24 R1 code generations reached the token cap. No policy passed a strict numeric task. This comparison cannot establish reasoning superiority, nor does it show that the code tier always beats R1 with a higher token budget.
- No observed learned-policy failure was fixed by switching to a different evaluated policy. The learned policy sent 14 cases to fast, 24 to code and 38 to strong. It never escalated in this replay, so generator improvements and output contracts merit a new experiment before tuning the cascade.

## Fresh measurements

Use a separate checkout. Move the four capture files (fast_dev, fast_eval, code_eval and strong_eval JSONL) into an archive before running python evaluation/capture.py. The collector resumes from existing IDs. Record versions separately when models or the host change. Recreate labels, replay and run the gate. To refresh the optional neural comparison, install the semantic extra and run python evaluation/minilm.py before replay. The baseline remains immutable unless deliberately replaced. The initial comparison validates reproducibility only. Replaying unchanged observations cannot detect drift in a live provider.

