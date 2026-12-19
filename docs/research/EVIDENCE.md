# Evidence index

## Prior work

* Chen, Zaharia and Zou's [FrugalGPT](https://arxiv.org/abs/2305.05176) studies cost-aware model cascades. Strata uses measurable structural checks and a bounded fallback. Its savings must be measured locally.
* Ong et al.'s [RouteLLM](https://arxiv.org/abs/2406.18665) trains routers using preference data. Here a narrower target is available from deterministic dev verifiers. It predicts task-contract compliance by the fast model.
* Reimers and Gurevych's [Sentence-BERT](https://arxiv.org/abs/1908.10084) motivates comparing sentence embeddings with cosine. The actual [MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) is evaluated separately from the offline token encoder.
* [GPTCache](https://github.com/zilliztech/GPTCache) provides prior art for semantic reuse. Strata's contribution is the integration, failure analysis and reproducible local comparison. No new algorithm or priority claim is asserted.

## Local observations

* [Inputs](../../data/manifests/sha256.json), [hardware](../../reports/hardware.json), [fast training measurements](../../reports/fast_dev.jsonl) and [labels](../../reports/dev_labels.json).
* Matched observations for [fast](../../reports/fast_eval.jsonl), [code](../../reports/code_eval.jsonl) and [strong](../../reports/strong_eval.jsonl). Each includes measured elapsed time, counts, completion text after tagged reasoning removal and a truncation flag.
* [Policy decisions](../../reports/decisions.jsonl), [controls](../../reports/controls.json), [MiniLM observations](../../reports/minilm.json), [contract probe](../../reports/contract_probe.json) and [load results](../../reports/load_and_chaos_report.md).
* [Independent aggregation](../../research/replication/comparison.json) and [browser evidence](../../docs/screenshots).
