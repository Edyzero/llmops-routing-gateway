# A longer answer can still break the contract

The [new twelve-case run](transfer.md) used the same prompts at 256 and 1,024 strong-model tokens. R1 truncations fell from 11 to zero. Only two longer outputs were fully correct JSON answers. For example, probe-1 returned 355 inside a fenced block with an explanation. The amount was correct, but a JSON client would reject the response.

## What portion is formatting?

After seeing this result we tested two **exploratory** changes. First, recover a single flat JSON object from a completed answer and grade its integer. Then send the same prompt under an Ollama JSON Schema constraint and apply the original strict grader to the fresh reply. The change to constrained decoding can also change reasoning. Do not treat the second column as an alternative headline score.

|Tier and cap|Strict original|Allow one embedded object|Constrain decoding, strict grade|
|---|---:|---:|---:|
|Llama 256|2/12|2/12|2/12|
|Coder 256, program tasks only|0/4|1/4|1/4|
|R1 1024|2/12|7/12|5/12|

Five additional R1 responses contained the expected answer inside extra text. Constraining output fixed the shape but still left seven wrong answers. All figures are exploratory, synthetic and dependent on this model build. [Constrained captures](transfer_structured.jsonl) · [Scoring implementation](../evaluation/format_ablation.py)

## Can the verifier recover a truncated response?

We chose four previously successful fast-tier tickets from the first benchmark. For each, the ASGI gateway requested a schema-conforming reply with a 256-token ceiling, bypassed the cache, and used the existing learned policy. A test adapter imposed a second, smaller upstream limit of 12 tokens on Llama only. Both tiers ran on real local Ollama. The extra limit simulates a provider misconfiguration. No model response or decision was injected.

|First-hop maximum|Escalated|Correct final replies|
|---|---:|---:|
|256|0/4|4/4|
|12|4/4|4/4|

The trace sequence verifies that an incomplete first result triggered a second call. This measures recovery under a deliberate fault. It says nothing about how often live traffic needs escalation. The original benchmark still had zero escalations. [Responses, costs and span names](cascade_drill.json) · [Adapter and ASGI experiment](../evaluation/cascade_drill.py)

## Reproduce

From the root with the [Python environment](../CONTRIBUTING.md), run `python -m evaluation.transfer` to rebuild the table and `python -m evaluation.format_ablation` to recompute the three comparisons. The tests check the drill traces against expected tickets.

For fresh calls start the local Ollama server and use the following commands. Each output path must be new. The generation settings and model tags follow the [original capture](../evaluation/capture.py). Changing model revisions or concurrency changes timings. Keep the original and new data separate.

```sh
python -m evaluation.transfer --capture .runtime/new-transfer.jsonl
python -m evaluation.format_ablation --capture .runtime/new-structured.jsonl
python -m evaluation.cascade_drill .runtime/new-drill.json
```

The formatting command compares a new constrained capture with the **committed** free-form reference. For a paired rerun use a clean experimental checkout and replace its local reference with the new free-form capture before comparison.
