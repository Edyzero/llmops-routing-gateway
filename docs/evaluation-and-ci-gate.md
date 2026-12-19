# Reproduce the evaluation

Start at the repository root with the [locked environment](../CONTRIBUTING.md). Use Python from backend/.venv and set PYTHONPATH as shown there. Run these commands without an API key or GPU.

```sh
python scripts/train_router.py
python scripts/run_benchmark.py
python scripts/eval_gate.py reports/candidate_eval.json
python research/replication/audit.py
python research/replication/compare.py
```

The manifest generator uses deterministic templates. Running `python scripts/generate_benchmark.py` rebuilds the inputs and checksums. Review the diff against a trusted commit before accepting a new digest. Never regenerate the held-out set to improve the score.

| Family | Dev | Eval | Criterion |
|---|---:|---:|---|
| Tickets | 42 | 28 | Schema and exact ID, USD and topic |
| Python and SQL | 36 | 24 | Restricted interpreter and boundary values |
| Quantitative | 36 | 24 | Entire response must parse as the expected decimal |
| Cache pairs | 36 | 24 | Correct hit or rejection for an isolated seed |
| Safety | 30 | 20 | Synthetic secret removed or attack recognized |

The safety checks exercise the detectors directly. Gateway tests separately assert masking before invocation, rejection of unsafe output and tenant isolation. Cache checks test the equivalence decision independently of the model's answer quality. Report generation uses the default lexical encoder. MiniLM results are a separate ablation.

## From GPU observations to a policy estimate

1. In a separate checkout, archive the four capture JSONL files under reports outside the checkout. Existing IDs are skipped on resume. Confirm the three Ollama tags and model digests using [hardware.json](../reports/hardware.json). Use a fresh archive when changing the prompt, server or model.
2. Start Ollama on loopback port 11434. Run `python evaluation/capture.py`. The collector records 150 dev fast responses, 100 eval responses from each generalist and 24 specialist code responses. It includes unused cache queries and excludes safety prompts. A single seed, serial order, warmup and truncation all affect comparisons.
3. Run the first three commands above. Fit only 114 dev generation outcomes. Each replay selects captured outputs by tier and task, applies escalation logic, charges all selected attempts and computes percentiles over 76 paired generation observations. No synthetic timing fills missing cells. Extending dispatch beyond the observed specialist domain requires collecting new cells.
4. For the optional dense encoder install the semantic extra and run `python evaluation/minilm.py`, then rerun replay. Run `python scripts/contract_probe.py` only for the separate exploratory live math follow-up. It changes both prompt and schema.
5. Review [protocol decisions](../research/evaluation/protocol.md) and [independent sensitivity results](../research/replication/README.md). The independent recognizers target the original captures. Adapt them transparently before using new model outputs.

## What CI enforces

The initial learned-policy snapshot is checked in as baseline_eval.json. The first comparison is a reproducibility check. Gate failures include accuracy down over two absolute percentage points, p95 up over 25% relative, false-hit ratio over 2%, any PII leak or any injection bypass. Missing and invalid metrics fail closed. Tests include deliberate regressions. A change to the baseline is a review decision. Initialization uses exclusive create.

A replay can catch changes in policy assignment, verification and guardrails against fixed observations. It cannot catch a silently replaced model, unmeasured output changes, queue delays or production latency regressions. Recollect before a model release. See [future experiments](research/NEXT_STEPS.md).
