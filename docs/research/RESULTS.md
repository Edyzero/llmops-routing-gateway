# Executive findings

The original joint target was missed. Under a 256-token cap, learned routing achieved 41/76 generation passes compared with 21/76 for static strong. Simulated spend fell 46.38% against the 50% minimum. Median inference improved 3.84× while p95 barely moved. No escalations occurred. There is no evidence here that a second call helped.

The heuristic produced 34 passes for roughly 36% of the learned policy's simulated cost. Static fast has the lowest cost and latency. The learned option leads on the specified grading rubric. Requiring bare code changes the leader to fast. The test set is templated and the code rubric was adjusted after inspecting examples. Treat the comparison as exploratory.

A number-only answer contract failed every math case. A post-hoc schema and prompt experiment through the live gateway recovered eight of 24 answers from the fast tier. Correct structure alone left 16 errors.

MiniLM raw cosine accepted all 12 near misses at every cutoff. Numeric vetoes prevented these errors. This is stronger evidence for checking operands than for any particular threshold.

[Full tables](../../reports/pareto_benchmark.md) · [Cache study](../../reports/cache_ablation.md) · [Load drill](../../reports/load_and_chaos_report.md) · [Sensitivity](../../research/replication/README.md)
