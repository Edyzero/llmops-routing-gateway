# Next experiments in priority order

1. Freeze an independent family-level holdout before seeing model answers. Publish separate correctness, format adherence and truncation measures. Include units, negation, distinct names and multilingual entities.
2. Pair 256, 512 and 1024-token R1 runs with cold and resident conditions. Randomize request order and report time to first verified response and time per correct answer.
3. Compare free-form, prompt-only and schema-enforced math outputs on new tasks. Include a deterministic calculator baseline. Measure both parser failures and wrong answers.
4. Study cache false positives with enough independent negatives. With zero failures, at least 149 independent negatives are required for a one-sided 95% binomial upper bound below 2% because 0.98^149 < 0.05. Stratify by entity and operand change. Shared templates invalidate the independence assumption.
5. Before multi-replica deployment, add atomic shared quota reservations, asynchronous telemetry backpressure, request deadlines and a shadow workload with paired outcome labels.
