# Request lifecycle

The API process owns one async HTTP client, a fitted router, shared circuit breakers, and a cache and admission window per configured tenant. The console reaches it through Vite in development or Nginx in Compose. There is no background data seeder. The UI polls the most recent 500 tenant traces.

```mermaid
sequenceDiagram
  participant C as Client
  participant G as FastAPI
  participant K as Tenant cache
  participant M as Ollama
  participant S as SQL
  C->>G: Chat request with virtual key
  G->>G: Admit, redact, classify
  G->>K: Lookup within request namespace
  alt miss or bypass
    G->>S: Reserve daily budget
    G->>M: Redacted messages
    M-->>G: Completion and token counts
    G->>S: Settle usage
    opt Learned fast result fails verifier
      G->>M: One strong attempt after reservation
    end
  else hit
    K-->>G: Previously validated reply
  end
  G->>G: Check output and response contract
  G->>S: Save trace and export spans
  G-->>C: JSON or buffered event stream
```

## Boundaries

1. Authentication accepts X-API-Key or Bearer credentials. Rate checks count admitted attempts including blocked requests. Token limits meter model usage. Exact hits spend no inference tokens.
2. Prompts are redacted before classification, persistence and inference. Tenant injection policy defaults to BLOCK. X-Block-PII requests rejection instead of redacted inference. Failures retain a trace ID when they occur inside the pipeline.
3. Router selection precedes lookup because the chosen tier is part of the namespace. Additional keys are tenant, policy, temperature, maximum output and schema. Multi-turn and non-user messages bypass caching. The latest message drives classification.
4. Two transport attempts on the nominal tier precede one fallback. A bad fast completion in learned mode skips the transport retry. Post-validation runs on hits too. Fast-to-strong recovery and strong-to-fast availability failover have different quality implications.
5. OTLP is optional. SQL stores trace summaries, spans, daily usage, policy overrides and shadow comparisons. Tenant credentials live in configuration. The 256-entry, 600-second LRU and local rate windows reset on restart.

## Deployment choices

The service bootstraps empty tables for local demos. For a new managed database set DATABASE_URL and run `alembic -c backend/alembic.ini upgrade head` before first start. Install the postgres extra for `postgresql+psycopg://...`. SQLite enables WAL. The disposable [staging environment](deployment.md) pairs PostgreSQL with Redis for shared admission across workers. The initial migration describes the same tables as SQLAlchemy metadata.

Keep one process when using SQLite. The event loop serializes the short read-modify-write reservation sections. Synchronous SQL, local vector encoding and classifier inference can stall other requests. The staging profile shares quotas. A larger deployment still needs bounded inference queues, key rotation, shared breaker coordination and an async export path. In-process memory and disk growth require independent limits.
