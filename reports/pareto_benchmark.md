# Paired Ollama benchmark

One recorded response per task and selected tier. Costs simulate API rates. Local API spend $0. Gemini NOT_TESTED.
Overall combines 76 generation tasks, 24 cache decisions and 20 guardrail checks. Model accuracy, latency, token throughput and USD use only the 76 generation tasks. Times include cold starts and exclude gateway overhead. Throughput counts all generated tokens, including retries.

|Policy|Overall|Model|p50 ms|p95 ms|Simulated USD/1k|Escalated|Output tok/s|
|---|---:|---:|---:|---:|---:|---:|---:|
|static_strong|54.17%|27.63%|3989.9|4086.5|1.1064|0.00%|59.2|
|static_fast|58.33%|34.21%|166.7|887.4|0.0213|0.00%|167.2|
|heuristic_router|65.00%|44.74%|420.4|4045.0|0.2155|0.00%|101.6|
|learned_cascade_router|70.83%|53.95%|1039.1|4076.0|0.5933|0.00%|71.3|

## Generation passes by category

|Policy|JSON /28|Code /24|Math /24|
|---|---:|---:|---:|
|static_strong|21|0|0|
|static_fast|14|12|0|
|heuristic_router|14|20|0|
|learned_cascade_router|21|20|0|
