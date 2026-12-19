# Independent replay check

From the repository root, use Python 3.11 or later with no third-party dependencies.

```sh
python research/replication/audit.py
python research/replication/compare.py
```

The first script reads the manifests and captures directly. It checks hashes, duplicate IDs and expected coverage. It compares JSON by canonical serialization and recognizes the observed arithmetic and SQL forms without executing model output. These recognizers are specific to the observed answers and cannot establish equivalence of arbitrary programs. The initial independent rubric took the last number as a numerical answer. After reviewing the benchmark rubric I added a strict math variant and a bare-code sensitivity check. Truncated replies receive no credit.

The second script checks the reported routes against captures, including billed tokens and latency from both calls on escalation. It uses the recorded route, so it does not validate the router's selection logic. Timing is a replay of inference observations. It excludes gateway and network overhead beyond the captured requests. Dollar values use simulated input/output rates per million tokens of $0.10/$0.30 for fast, $0.25/$0.75 for code and $1.50/$6.00 for strong.

## What the split tests

No evaluation ID or exact prompt occurs in development. All 120 prompts match development prompts after replacing each digit run with a placeholder. This measures transfer to new values inside familiar templates. A stronger test would hold out entire templates and include unfamiliar phrasing. Only 76 prompts measure generation. The other 44 exercise common controls and can narrow apparent differences in overall accuracy. Even zero false hits on 12 negative pairs has a one-sided 95% exact binomial upper bound of about 22% under independent sampling. The repeated templates further limit that interpretation.

## Scoring sensitivity

Fast receives 43/76 under the initial rubric and 26/76 with strict math formatting. For example, math-101 ends with “33 trips” despite the number-only instruction. The final number can also be an intermediate value, so this permissive rubric is a sensitivity check. The code specialist receives credit for 22/24 snippets when extracted from fenced blocks and 0/24 when fences are disallowed. For example, code-104 contains a correct SQL query wrapped in prose that falsely claims SQLite lacks DISTINCT. In code-110 the query names the wrong table, so extracting the snippet still fails.

## Static controls

| Tier | Cases | Strict math, fenced code | Last number, fenced code | Strict math, bare code | Truncated | Median ms | Simulated USD, total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fast | 76 | 26 | 43 | 26 | 0 | 166.6745 | 0.0016168 |
| Strong | 76 | 21 | 21 | 21 | 48 | 3989.874 | 0.0840885 |
| Specialist, code subset | 24 | 22 | 22 | 0 | 0 | 950.113 | 0.00260475 |

Every strong code and math response hit the 256-token limit. The strong score reflects that limit and cannot establish performance at larger budgets. The fast tier predicted billing for every JSON ticket, so its 14/28 JSON passes require no discrimination. These results do not support treating either static model as an oracle.

## Reconciliation

The independent first-snippet check initially disagreed on code-108 and code-118 for both routed policies. Each supplies a correct query followed by a second query that removes duplicates. Rejecting multiple blocks as the benchmark requires gives 20 specialist passes. With this adjustment and strict math, all 304 generation decisions agree on pass status, duration, simulated cost and output token counts. The seven reported metrics for each policy agree to numerical precision. Overall accuracy uses the 44 recorded control results as supplied. The audit does not rerun embeddings or safety filters.

| Policy | Benchmark generation passes | Strict math and bare code | Last number and first snippet |
| --- | ---: | ---: | ---: |
| Strong | 21 | 21 | 21 |
| Fast | 26 | 26 | 43 |
| Heuristic | 34 | 14 | 45 |
| Learned | 41 | 21 | 43 |

The ranking changes with the output contract. The learned policy's 20-pass advantage over strong disappears when responses must contain bare code. No recorded request escalated, so the replay cannot establish the benefit of retries. Learned median latency improves by about 3.84× over strong, but simulated spend falls by only 46.38%, missing the 50% target.
