# Strata LLMOps Gateway

[![CI](https://github.com/Edyzero/llmops-routing-gateway/actions/workflows/ci.yml/badge.svg)](https://github.com/Edyzero/llmops-routing-gateway/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-306998)
![License MIT](https://img.shields.io/badge/license-MIT-16786b)

Route OpenAI chat requests across three local models, inspect every decision, and replay real model responses in CI without a GPU. Built for teams deciding whether a cheaper model can safely take over part of a workload.

**The result** · On 76 generation tasks, the learned policy passed **41** versus **21** for DeepSeek R1 at the same 256-token limit. Median inference time fell from **3.99 s to 1.04 s**. Simulated token cost fell **46.38%**, short of the 50% goal. All 48 R1 math and code responses hit the output cap. These results describe a constrained workflow and depend on grading rules. [Read the independent review](research/replication/README.md).

[Walkthrough](docs/walkthrough.md) · [Architecture](docs/architecture.md) · [Benchmark](reports/pareto_benchmark.md) · [Failure analysis](reports/failure_analysis.md) · [Deployment](docs/deployment.md)

![Strata overview with requests, latency distribution, tier usage and breaker health](docs/screenshots/overview.png)

*Console screenshots use deterministic fixture traffic. Evaluation charts use the checked-in Ollama replay.*

## Try it in three minutes

With Docker Compose on Windows, macOS or Linux, run from the repository root.

```sh
docker compose up --build
```

Open [the console](http://127.0.0.1:5173) and [API docs](http://127.0.0.1:8000/docs). The loopback demo uses the key `strata-local`. Send “What is 15% of 200?” twice in Playground. Inspect the second trace to see which work disappeared. To enable the fault lab, set `ENABLE_CHAOS=1` in a local `.env` and recreate the service. [Security and tenant setup](docs/research/SECURITY.md).

### Native development

Install uv and Node 22. From the root, run the API and UI in separate terminals. The same commands work in PowerShell and POSIX shells.

```sh
uv sync --project backend --frozen --python 3.12
uv run --project backend uvicorn --app-dir backend --factory app.api.gateway:create_app --port 8000
```

```sh
cd frontend
npm ci
npm run dev
```

For real inference, start Ollama and pull `llama3.2:latest`, `deepseek-coder:6.7b` and `deepseek-r1:14b`. Set `$env:PROVIDER="ollama"` in PowerShell or `export PROVIDER=ollama` on macOS/Linux before starting the API. The default fixture makes no model calls. With Docker, the host Ollama service must be reachable from the container. Prefer native mode for a loopback-only Ollama server.

### Call the gateway

```sh
curl http://127.0.0.1:8000/v1/chat/completions \
  -H 'Content-Type: application/json' -H 'X-API-Key: strata-local' \
  -d '{"model":"learned_cascade_router","messages":[{"role":"user","content":"What is 15% of 200?"}]}'
```

```python
from openai import OpenAI

client = OpenAI(base_url="http://127.0.0.1:8000/v1", api_key="strata-local")
for chunk in client.chat.completions.create(
    model="auto", stream=True,
    messages=[{"role": "user", "content": "Calculate 15% of 200."}],
):
    print(chunk.choices[0].delta.content or "", end="")
```

Chat supports text messages, temperature, max_tokens, JSON object or restricted JSON Schema and SSE. SSE chunks are emitted **after** full-answer validation. Tool calls, images and real-time token forwarding are outside this subset.

## Inside a request

```mermaid
flowchart LR
  A[Chat client] --> B[Tenant admission]
  B --> C[Redact and scan]
  C --> D[Choose policy and tier]
  D --> E{Safe cache hit?}
  E -->|yes| G[Validate output]
  E -->|no| F[Reserve budget and call tier]
  F -->|failure or weak answer| H[Bounded fallback]
  H --> G
  F --> G
  G --> I[JSON or buffered SSE]
  D -.-> T[OpenTelemetry → SQL → console]
  F -.-> T
  G -.-> T
```

![Trace inspector with span timings](docs/screenshots/traces.png)

## Evidence from the RTX 3090

[Hardware and model digests](reports/hardware.json) · [Per-request decisions](reports/decisions.jsonl) · [Reproduction commands](docs/evaluation-and-ci-gate.md)

| Policy | Passes / 76 | Overall / 120 | p50 | p95 | Simulated USD / 1k |
|---|---:|---:|---:|---:|---:|
| Static strong | 21 | 54.17% | 3,990 ms | 4,087 ms | 1.1064 |
| Static fast | 26 | 58.33% | 167 ms | 887 ms | 0.0213 |
| Heuristic | 34 | 65.00% | 420 ms | 4,045 ms | 0.2155 |
| Learned cascade | 41 | 70.83% | 1,039 ms | 4,076 ms | 0.5933 |

**How to interpret this table.** Each policy replays matched, serial Ollama observations. Latency and simulated cost cover generation only. Overall adds 24 lexical cache checks and 20 safety controls shared by all policies. Local API spend was **$0**. Electricity and hardware costs are excluded. Gemini is **NOT_TESTED**. [Rate assumptions](docs/routing-and-economics.md).

* The learned router selected the specialist for code and never escalated on this sample. No measured benefit can be assigned to the second stage.
* All evaluation prompts reuse development templates with different values. The exploratory grader accepts a single fenced code block, a rule refined after seeing outputs. Requiring bare code removes the learned advantage over strong.
* No policy passed a strict numeric-only math case. A separate [live gateway probe](reports/contract_probe.json) recovered 8/24 fast-model cases by asking for a schema-constrained JSON answer. This changed both prompt and format.

### Does the result carry over to different tasks?

On [12 new cases](reports/transfer.md), the learned policy passed **0/12** at the original cap and **1/12** with more room for reasoning. Static fast passed **2/12**. The original ranking did not hold. Raising R1's limit from 256 to 1,024 tokens eliminated 11 truncations but left only two fully correct JSON replies. A separate [formatting and recovery study](reports/format-and-recovery.md) found that five more replies contained the right JSON inside extra text. All four deliberately truncated first attempts in a controlled ticket drill recovered through the second tier.

### What happens when only a number changes?

| MiniLM cosine cutoff | Paraphrases accepted / 12 | Wrong raw hits / 12 | Wrong hits after numeric check / 12 |
|---|---:|---:|---:|
| 0.85 | 12 | 12 | 0 |
| 0.90 | 2 | 12 | 0 |
| 0.93 | 0 | 12 | 0 |
| 0.95 | 0 | 12 | 0 |
| 0.97 | 0 | 12 | 0 |

Raising the threshold alone rejected paraphrases while still accepting changed operands. The ordered-number check rejected every observed near miss. Twelve negatives are too few to establish a 2% population error bound. The default offline encoder uses token hashing. [Compare both encoders](reports/cache_ablation.md).

![Evaluation console](docs/screenshots/evaluation.png)

### Operational checks

[Load and chaos report](reports/load_and_chaos_report.md) · [Observability](docs/observability-and-resilience.md) · [Test commands](docs/research/CONTRIBUTING.md)

The in-process fixture drill measured 123.6 requests/s on bypass and 417.7 requests/s on exact hits. All ten requests survived the simulated 503 storm. These are application measurements with synthetic upstream delays. The default demo runs on a single worker. The [staging drill](docs/deployment.md) exercises two API processes with shared PostgreSQL and Redis, including a dependency outage. Read the [deployment limits](docs/research/SECURITY.md) before using customer data.

## Research record

[Objective](docs/research/OBJECTIVE.md) · [Hypotheses](docs/research/HYPOTHESES.md) · [State](docs/research/STATE.md) · [Evidence](docs/research/EVIDENCE.md) · [Results](docs/research/RESULTS.md) · [Failure ledger](docs/research/FAILURE_LEDGER.md) · [Validation](docs/research/VALIDATION.md) · [Next experiments](docs/research/NEXT_STEPS.md)

MIT © Edyzero
