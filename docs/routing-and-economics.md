# Routing and economics

| Alias | Upstream | Simulated USD / million input | Output |
|---|---|---:|---:|
| fast | llama3.2:latest | 0.10 | 0.30 |
| code | deepseek-coder:6.7b | 0.25 | 0.75 |
| strong | deepseek-r1:14b | 1.50 | 6.00 |

These are fixed experimental weights. For every measured attempt multiply prompt and generated tokens by the corresponding rates, sum both products and divide by one million. Sum attempts before averaging across requests. Local API charges were zero. The dashboard's saved amount compares each result against **the same token counts** priced as strong. This estimate differs from the benchmark, which uses strong's own measured lengths. Shadow usage counts against the tenant budget separately.

## Choosing a policy

Static controls pin the first tier while retaining availability fallback. The heuristic sends recognizable code directly to code, then looks at length, braces and reasoning patterns. The learned policy also dispatches code first. For other prompts, fit TF-IDF unigrams and bigrams with five structural signals and logistic regression on 114 measured fast-tier outcomes. The 0.65 decision threshold is fixed. Posterior scores have no independent calibration. A missing or single-class label file triggers a visibly labeled heuristic cold start.

A refusal, empty response, truncation or schema violation can trigger a second call after fast inference. A wrong but valid classification is invisible to this verifier. No held-out request exercised escalation. A controlled integration test covers that branch.

The learned policy produced seven more passes than the heuristic for about $0.378 extra per thousand generation requests. The heuristic has lower median latency. Neither dominates the other. The strong configuration lost on all three axes under this cap.

## Cache intervention

Exact matches use a SHA-256 key over a namespace and trimmed prompt. Approximate matches compare normalized vectors within a tenant. The lexical encoder requires equal analyzed token order. Both modes veto conflicting numeric, arithmetic, negation and capitalized-name sequences. Never infer equivalence from a high dot product alone. Temperature above 0.3, PII, injection flags and X-Cache-Bypass true disable both reads and writes.

To try MiniLM, run `uv sync --project backend --extra semantic`, set EMBEDDING to `sentence-transformers/all-MiniLM-L6-v2` and include `--extra semantic` on uv run. The first load may download model weights. At the default 0.94 the tested MiniLM paraphrases all missed. Calibrate against your own entities, dates, currencies, negations and instructions. Threshold 0.85 worked only on this small numeric family.

## Budget semantics

RPM and TPM use a 60-second sliding window. With REDIS_URL set, the check and adjustment run in Redis across replicas. Before each invocation the gateway reserves a conservative UTF-8 byte estimate plus message overhead and maximum output at that tier's rates. Successful calls settle to provider counts. Transport failures release the reservation. UTC daily totals survive restarts, but interrupted requests can leave reservations behind. This is an admission control for simulated spend. It cannot guarantee external billing if provider accounting exceeds the estimate or a timed-out call is charged.
