# Tracing and failure recovery

Start with the X-Gateway-Trace-Id header. Query `GET /api/v1/traces/{id}` with the same key. The parent span is gateway.request. Child spans cover guardrail.input, router.classify, cache.lookup, upstream.invoke, cascade.escalate when needed, and guardrail.output. Cache hits omit inference. Missing downstream spans help locate a rejection. The recorded row measures gateway handling before final trace persistence and stream delivery. Client wall time includes those costs.

The OpenTelemetry SDK emits to SQLAlchemySpanExporter, which batches completed spans by root and writes one transaction per tree. Trace metadata and spans commit separately. An interrupted write can leave a summary without spans. Tied clock readings sort the parent first. The optional OTLP HTTP exporter uses a batch processor. To try Jaeger, set OTLP_ENDPOINT to `http://jaeger:4318/v1/traces` in .env and run `docker compose --profile tracing up --build`. View port 16686. Native runs require the otlp extra.

## Failure drill

Enable chaos only on an isolated demo. Pick fast and 503, choose static_fast and bypass the cache. The third consecutive failed attempt trips the breaker. During OPEN the tier is skipped. After ten seconds one HALF_OPEN probe can enter. A successful probe restores CLOSED. A failed probe resets cooldown. A first-tier transport error waits 25 ms before continuing. The strong fallback has a single attempt. A double outage returns 503.

The lab injects a three-second delay, simulated timeout, 429, 503 or malformed-response error. These are deterministic adapter faults. They do not simulate socket exhaustion or cluster partitions. A real provider timeout defaults to 120 seconds per call. Stop injection before probing. See the [measured drill](../reports/load_and_chaos_report.md) for the shorter test cooldown.

## Shadow comparison

Set SHADOW_MODEL to fast, code or strong, and SHADOW_RATE to a fraction between 0 and 1. Distinct candidate calls run in background tasks and share the tenant budget. Query the shadows table by trace_id for the redacted candidate and exact-match flag. The primary reply is in traces.data. Compare task scores separately when formatting differs. Delivery is best effort and can be lost on process failure.

The optional cloud candidate requires the cloud extra, PROVIDER=ollama, SHADOW_MODEL=cloud, a positive sample rate and GEMINI_API_KEY. This sends redacted inputs externally and can incur real charges. It was not enabled in this project. Automatic fallback stays local.
