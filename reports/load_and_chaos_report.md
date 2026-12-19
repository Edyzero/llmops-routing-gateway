# In-process HTTP load and outage drill

Windows · Python 3.12 · SQLite WAL · 8 concurrent callers · 120 completions per phase. ASGITransport includes routing, validation, trace export and persistence. No network or GPU. Strong fixture sleeps 20 ms. One warmup before timing.

|Phase|RPS|p50 ms|p95 ms|p99 ms|
|---|---:|---:|---:|---:|
|Bypass|123.6|49.91|107.48|129.22|
|Exact|417.7|12.20|21.35|23.52|

Median speedup 4.09×. Ten consecutive requests survived injected fast-tier 503s via strong fallback. First failover completed in 106.3 ms. Observed OPEN after two requests (three failed attempts) at 190.2 ms. Observed HALF_OPEN then successful CLOSED probe 986.0 ms after observing OPEN. Cooldown set to one second. Polls include state retrieval time.
