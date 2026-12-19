# Failure ledger

| Observation | Diagnosis and response | Residual issue |
|---|---|---|
| Dependency resolution failed | Sandbox DNS prevented PyPI access. Approved dependency downloads produced uv.lock. | Fresh installs require a network or populated caches. |
| A dev query matched a test seed | The first overlap check compared queries only. Revised and recaptured an unused dev operand. Tests now include cache seeds. | All templates recur. |
| Impossible first loads | Two dev examples started with too few crates. Corrected, remeasured and refit. | Aggregate result unchanged. |
| Reversed itinerary hit | Bag-of-words lost order. Added ordered lexical checks and entity guards. | Dense lowercase entities remain risky. |
| R1 provided incomplete answers | Reasoning consumed the cap on all code and math cases. Retained failures. | Larger budgets need separate testing. |
| Code graders disagreed | Two completions had a second incompatible block. The main grader rejects ambiguity. | Rankings depend on extraction rules. |
| Math compliance was zero | Prose violates the required format. Tested JSON responses separately, recovering 8/24. | Structural validity cannot guarantee arithmetic. |
| Tied span timestamps | Clock granularity could place a child first. Order ties by parent presence. | Tiny durations are noisy. |
| First Compose CI probe reset | A published port existed before the API was ready. Added health checks and a proxied chat assertion. | A local Docker daemon was unavailable. |

See [review notes](../../research/replication/README.md) and the [case-level ledger](../../reports/failure_analysis.md).
