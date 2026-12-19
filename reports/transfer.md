# Transfer across task families

Twelve synthetic cases cover ledger reconciliation, scheduling and program output. Each asks for one JSON integer, without constrained decoding. The dev-trained router and the original thresholds stay fixed. Exact grading rejects extra text, extra fields, booleans and truncated responses.

The same fast and specialist captures are reused across both strong-tier limits. Each row replays model selection and adds the duration and token cost of any escalation. No cache, transport retry or gateway overhead is modeled. Serial GPU captures include cold loads. Dollar amounts use simulated rates. Local API spend was zero.

|Strong cap|Policy|Pass /12|Truncated final|Escalations|Median ms|Sim. USD /1k|
|---:|---|---:|---:|---:|---:|---:|
|256|static_strong|0|11|0|3997.6|1.6039|
|256|static_fast|2|0|0|68.6|0.0090|
|256|heuristic_router|2|2|0|898.8|0.3217|
|256|learned_cascade_router|0|8|0|3956.3|1.1234|
|1024|static_strong|2|0|0|7289.0|3.0334|
|1024|static_fast|2|0|0|68.6|0.0090|
|1024|heuristic_router|2|1|0|898.8|0.3832|
|1024|learned_cascade_router|1|1|0|5757.8|1.9574|

## Where the router sends unfamiliar work

|Case|Expected|First tier|Fast 256|Strong 256|Strong 1024|
|---|---:|---|---|---|---|
|probe-1|355|strong|miss|cut off|miss|
|probe-2|100|strong|miss|cut off|miss|
|probe-3|116|strong|miss|cut off|miss|
|probe-4|25|strong|miss|miss|miss|
|probe-5|30|strong|miss|cut off|miss|
|probe-6|2|strong|pass|cut off|pass|
|probe-7|19|strong|miss|cut off|miss|
|probe-8|6|strong|pass|cut off|miss|
|probe-9|10|code|miss|cut off|miss|
|probe-10|2|code|miss|cut off|miss|
|probe-11|1|code|miss|cut off|miss|
|probe-12|45|code|miss|cut off|pass|

The prompts were authored for this follow-up after inspecting v1. They are new task families, not an independent human assessment. No results enter training or replace the CI baseline. The program tasks test output prediction rather than generation of a full function. This sample is too small to choose a default policy.

Manifest SHA-256 `47b14dd2e1802669177cd9eef83006b0acfde9ef92cb180de16fa97be81c2d63`. [Prompts](../data/manifests/transfer.json) · [Captures](transfer_calls.jsonl)
