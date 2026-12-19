"""OpenAI chat subset and tenant-scoped control plane."""

import asyncio
import json
import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from opentelemetry.context import Context
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.contracts import Chat, completion
from app.api.control import install_controls
from app.core.tenants import Tenant
from app.db import Store
from app.providers import Provider
from app.routing import Router
from app.services.inference import Inference
from app.telemetry import tracing

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports"


def create_app(database=None, mode=None, tenants=None, chaos=None, provider=None, cooldown=10):
    store = Store(database or os.getenv("DATABASE_URL", "sqlite:///strata.db"))
    telemetry = tracing(store)
    tracer = telemetry.get_tracer("strata")
    provider = provider or Provider(
        mode or os.getenv("PROVIDER", "fixture"), os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
    )
    labels = REPORTS / "dev_labels.json"
    router = Router(str(labels) if labels.exists() else None)
    embedding = os.getenv("EMBEDDING", "lexical")
    keys = tenants or json.loads(os.getenv("TENANTS", '{"strata-local":{"name":"demo","admin":true}}'))
    staging = os.getenv("STRATA_STAGE") == "staging"
    if staging and (
        "strata-local" in keys
        or any(len(key) < 24 for key in keys)
        or not keys
        or not os.getenv("REDIS_URL")
        or store.engine.dialect.name != "postgresql"
        or os.getenv("ENABLE_CHAOS") == "1"
    ):
        raise RuntimeError("Staging requires private tenant keys, PostgreSQL, Redis and disabled chaos")
    redis = (
        Redis.from_url(os.environ["REDIS_URL"], socket_connect_timeout=1, socket_timeout=1)
        if os.getenv("REDIS_URL")
        else None
    )
    accounts = {k: Tenant(store, v["name"], v, embedding, redis) for k, v in keys.items()}
    if "" in accounts or len({v.name for v in accounts.values()}) != len(accounts):
        raise ValueError("Use distinct tenants and nonempty keys")
    enabled = chaos if chaos is not None else os.getenv("ENABLE_CHAOS") == "1"
    service = Inference(store, provider, tracer, router, embedding, enabled, cooldown)

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            await service.close()
            if redis is not None:
                redis.close()
            telemetry.shutdown()
            store.engine.dispose()

    app = FastAPI(title="Strata Gateway", lifespan=lifespan)
    app.state.store = store

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Invalid request fields"}, 422)

    def auth(request: Request):
        key = request.headers.get("x-api-key") or request.headers.get("authorization", "").removeprefix(
            "Bearer "
        )
        if key not in accounts:
            raise HTTPException(401, "Invalid tenant key")
        return accounts[key]

    @app.get("/health")
    async def health():
        return {"status": "ok", "provider": provider.mode, "trained": router.trained}

    @app.get("/ready")
    def ready():
        try:
            with store.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            if redis is not None:
                redis.ping()
        except (RedisError, SQLAlchemyError):
            raise HTTPException(503, "Dependency unavailable") from None
        return {"status": "ready"}

    install_controls(app, auth, service, REPORTS)

    @app.post("/v1/chat/completions")
    async def chat(body: Chat, request: Request, t: Tenant = Depends(auth)):
        start = time.perf_counter()
        with tracer.start_as_current_span(
            "gateway.request", context=Context(), record_exception=False, set_status_on_exception=False
        ) as root:
            tid = f"{root.get_span_context().trace_id:032x}"
            row = dict(
                id=tid,
                created=datetime.now(UTC).isoformat(),
                tenant=t.name,
                status=200,
                tier="none",
                policy=t.policy if body.model == "auto" else body.model,
                reason="blocked",
                cache="bypass",
                escalated=False,
                pii_redacted=False,
                injection=False,
                cost_usd=0.0,
                saved_usd=0.0,
                tokens=0,
                input="",
                output="",
            )
            try:
                reply = await service.run(body, request.headers, t, row, t.limits.admit())
            except HTTPException as exc:
                row["status"] = exc.status_code
                exc.headers = {"X-Gateway-Trace-Id": tid}
                raise
            except asyncio.CancelledError:
                row["status"] = 499
                raise
            except Exception:
                row["status"] = 500
                raise
            finally:
                row["latency_ms"] = (time.perf_counter() - start) * 1000
                root.set_attribute("http.response.status_code", row["status"])
                store.save(row)
                record = json.dumps({k: row[k] for k in ("id", "status", "tier", "latency_ms")})
                if staging:
                    # CloudWatch's JSON filter requires the record without a log-level prefix.
                    print(record, file=sys.stdout, flush=True)
                else:
                    logging.getLogger("uvicorn.error").info(record)
        return completion(row, reply, body.stream)

    return app
