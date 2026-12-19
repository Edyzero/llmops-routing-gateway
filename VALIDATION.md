# Verification record

* Python 3.12.16 on Windows passed Ruff, mypy, Alembic upgrade and metadata check, 35 tests with 91.20% gateway statement coverage, and the offline smoke test. SDK integration covers JSON and buffered SSE.
* A recording provider observed ten redacted safety inputs and no upstream call for ten blocked attacks. The tests also exercise quota contention, tenant isolation, invalid output, shadow recording, fallback and breaker recovery. This sample does not establish comprehensive PII or injection protection.
* [Chrome review](research/console/README.md) passed two unit tests and two journeys across six routes on desktop and mobile. Operational traffic was synthetic. [Hosted CI](https://github.com/Edyzero/llmops-routing-gateway/actions/runs/50463993810) exercised Linux, Chromium, container builds and a proxied chat request.
* [Independent review](research/replication/README.md) reconciled 304 generation decisions and policy totals using separate recognition and aggregation code. It reused declared routes and control outcomes. It did not repeat all GPU calls or independently fit the classifier.
* The [baseline](reports/baseline_eval.json) and [candidate](reports/candidate_eval.json) initially match by design. Fault tests verify rejection of bad candidates. There is no evidence yet of longitudinal stability.
* No formal correctness theorem is claimed. The measured effects are conditional on the observed inputs, hardware, scorer and budget. Gemini, external OTLP/Jaeger and live PostgreSQL were not exercised.
