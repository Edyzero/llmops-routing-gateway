"""OpenAI chat subset and tenant-scoped control plane."""

import asyncio
import json
import logging
import os
import random
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from opentelemetry.context import Context
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.cache import Cache
from app.core.limits import Limits
from app.db import Store, policies, shadows
from app.guardrails import injection, redact, valid
from app.providers import MODELS, Provider, UpstreamError, cost
from app.resilience import Breaker, inject
from app.routing import Router, escalate
from app.telemetry import tracing

ROOT = Path(__file__).resolve().parents[3]
REPORTS = ROOT / "reports"
Policy = Literal["static_fast", "static_strong", "heuristic_router", "learned_cascade_router"]
Tier = Literal["fast", "strong", "code"]


class Message(BaseModel):
    role: Literal["user", "assistant", "system", "developer"]
    content: str = Field(min_length=1, max_length=16000)


class Chat(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[Message] = Field(min_length=1, max_length=32)
    model: Policy | Literal["auto"] = "auto"
    stream: bool = False
    temperature: float = Field(default=0, ge=0, le=2)
    max_tokens: int = Field(default=512, ge=1, le=4096)
    response_format: dict[str, Any] | None = None


class Config(BaseModel):
    policy: Policy | None = None
    threshold: float | None = Field(default=None, ge=0, le=1)
    tier: Tier | None = None
    fault: Literal["none", "503", "429", "bad_json", "timeout", "latency"] | None = None


class Tenant:
    def __init__(self, store, name, settings, embedding):
        self.name = name
        self.block = settings.get("injection", "BLOCK") != "LOG_ONLY"
        self.admin = settings.get("admin", False)
        self.limits = Limits(store, name, settings.get("quota", {}))
        self.cache = Cache(embedding=embedding)
        with store.engine.connect() as c:
            row = c.execute(select(policies).filter_by(tenant=name)).first()
        self.policy = row.policy if row else "heuristic_router"
        self.threshold = row.threshold if row else 0.94


def completion(row, reply, stream):
    meta = dict(id="chatcmpl-" + row["id"], created=int(time.time()), model=MODELS[row["tier"]])
    headers = {
        "X-Gateway-" + k: str(v)
        for k, v in {
            "Trace-Id": row["id"],
            "Model-Used": meta["model"],
            "Cache-Status": row["cache"],
            "Route-Reason": row["reason"],
            "Latency-Ms": round(row["latency_ms"], 3),
        }.items()
    }
    finish = "length" if reply.truncated else "stop"
    if not stream:
        return JSONResponse(
            dict(
                **meta,
                object="chat.completion",
                choices=[
                    dict(index=0, message=dict(role="assistant", content=reply.text), finish_reason=finish)
                ],
                usage=dict(
                    prompt_tokens=reply.input_tokens,
                    completion_tokens=reply.output_tokens,
                    total_tokens=reply.input_tokens + reply.output_tokens,
                ),
            ),
            headers=headers,
        )

    async def events():
        # Buffer until the entire answer passes output checks.
        deltas = [{"role": "assistant"}] + [
            {"content": reply.text[i : i + 32]} for i in range(0, len(reply.text), 32)
        ]
        for delta in [*deltas, {}]:
            packet = dict(
                **meta,
                object="chat.completion.chunk",
                choices=[dict(index=0, delta=delta, finish_reason=None if delta else finish)],
            )
            yield "data: " + json.dumps(packet) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)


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
    accounts = {k: Tenant(store, v["name"], v, embedding) for k, v in keys.items()}
    if "" in accounts or len({v.name for v in accounts.values()}) != len(accounts):
        raise ValueError("Use distinct tenants and nonempty keys")
    enabled = chaos if chaos is not None else os.getenv("ENABLE_CHAOS") == "1"
    breakers = {tier: Breaker(cooldown=cooldown) for tier in ("fast", "code", "strong")}
    faults = dict.fromkeys(breakers, "none")
    tasks: set[asyncio.Task] = set()

    @asynccontextmanager
    async def lifespan(app):
        yield
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await provider.close()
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

    @app.get("/api/v1/state")
    async def state(t: Tenant = Depends(auth)):
        return dict(
            mode=provider.mode,
            policy=t.policy,
            threshold=t.threshold,
            breakers={k: b.state for k, b in breakers.items()},
            faults=faults,
            chaos_enabled=enabled and t.admin,
            quota=t.limits.snapshot(),
            cache=t.cache.entries(),
            traces=store.recent(t.name),
            embedding=embedding,
        )

    @app.get("/api/v1/traces/{tid}")
    async def detail(tid: str, t: Tenant = Depends(auth)):
        return store.detail(t.name, tid) or JSONResponse({"detail": "Unknown trace"}, 404)

    @app.get("/api/v1/reports")
    async def reports(t: Tenant = Depends(auth)):
        file = REPORTS / "pareto_benchmark.json"
        return (
            json.loads(file.read_text(encoding="utf8"))
            if file.exists()
            else dict(mode="pending", policies=[], ablation=[], gate=None)
        )

    @app.post("/api/v1/config")
    async def config(change: Config, t: Tenant = Depends(auth)):
        if change.tier or change.fault:
            if not enabled or not t.admin:
                raise HTTPException(403, "Chaos disabled")
            if not change.tier or not change.fault:
                raise HTTPException(422, "Specify tier and fault")
            faults[change.tier] = change.fault
        if change.policy or change.threshold is not None:
            t.policy = change.policy or t.policy
            if change.threshold is not None:
                t.threshold = change.threshold
            with store.engine.begin() as c:
                c.execute(policies.delete().filter_by(tenant=t.name))
                c.execute(policies.insert().values(tenant=t.name, policy=t.policy, threshold=t.threshold))
        return await state(t)

    async def shadow(t, entry, tid, body, msgs, schema, answer, estimate, tier):
        try:
            settle = t.limits.reserve(entry, tier, estimate, body.max_tokens)
        except HTTPException:
            return
        try:
            result = await provider.invoke(tier, msgs, body.temperature, body.max_tokens, schema)
        except UpstreamError:
            settle()
            return
        settle(result.input_tokens, result.output_tokens)
        with store.engine.begin() as c:
            c.execute(
                shadows.insert().values(
                    trace_id=tid,
                    tier=tier,
                    matched=int(answer == result.text),
                    candidate=redact(result.text)[0],
                )
            )

    async def pipeline(body, request, t, row, entry):
        with tracer.start_as_current_span("guardrail.input"):
            msgs = []
            for m in body.messages:
                text, bindings = redact(m.content)
                row["pii_redacted"] |= bool(bindings)
                row["injection"] |= injection(m.content)
                msgs.append(dict(role="system" if m.role == "developer" else m.role, content=text))
            prompt = msgs[-1]["content"]
            row["input"] = "\n".join(m["content"] for m in msgs)
            if (row["injection"] and t.block) or (
                row["pii_redacted"] and request.headers.get("x-block-pii") == "true"
            ):
                raise HTTPException(400, "Blocked by input guardrail")
            fmt = body.response_format or {}
            schema = None
            if fmt.get("type") == "json_object":
                schema = {"type": "object"}
            elif fmt.get("type") == "json_schema" and isinstance(fmt.get("json_schema"), dict):
                schema = fmt["json_schema"].get("schema")
                raw = json.dumps(schema, ensure_ascii=False)
                if (
                    not isinstance(schema, dict)
                    or len(raw) > 8192
                    or redact(raw)[1]
                    or injection(raw)
                    or any(k in raw for k in ('"$', '"pattern'))
                ):
                    raise HTTPException(400, "Unsupported schema")
            elif fmt.get("type", "text") != "text":
                raise HTTPException(400, "Unsupported response format")
            estimate = sum(len(m["content"].encode()) + 32 for m in msgs) + 128
            if estimate > 32768:
                raise HTTPException(413, "Context too large")

        with tracer.start_as_current_span("router.classify"):
            initial, row["reason"] = router.choose(row["policy"], prompt)
            row["tier"] = initial

        with tracer.start_as_current_span("cache.lookup"):
            use_cache = not (
                row["pii_redacted"]
                or row["injection"]
                or body.temperature > 0.3
                or request.headers.get("x-cache-bypass", "").lower() == "true"
                or len(msgs) > 1
                or msgs[0]["role"] != "user"
            )
            namespace = json.dumps(
                [t.name, row["policy"], initial, body.temperature, body.max_tokens, schema], sort_keys=True
            )
            reply = None
            if use_cache:
                reply, row["cache"] = t.cache.lookup(namespace, prompt, t.threshold)
        fallback = "strong" if initial != "strong" else "fast"
        if not reply:
            skip_retry = False
            for tier in [initial, initial, fallback]:
                if tier == initial and skip_retry:
                    continue
                breaker = breakers[tier]
                if not breaker.allow():
                    continue
                row["tier"] = tier
                if tier != initial:
                    row["escalated"] = True
                    row["reason"] += "/fallback"
                try:
                    settle = t.limits.reserve(entry, tier, estimate, body.max_tokens)
                except HTTPException:
                    breaker.probing = False
                    raise
                try:
                    with tracer.start_as_current_span("upstream.invoke") as span:
                        span.set_attribute("tier", tier)
                        await inject(faults[tier])
                        result = await provider.invoke(tier, msgs, body.temperature, body.max_tokens, schema)
                except (UpstreamError, asyncio.CancelledError) as exc:
                    settle()
                    breaker.failure()
                    if isinstance(exc, asyncio.CancelledError):
                        raise
                    if tier == initial:
                        await asyncio.sleep(0.025)
                    continue
                breaker.success()
                settle(result.input_tokens, result.output_tokens)
                row["tokens"] += result.input_tokens + result.output_tokens
                row["cost_usd"] += cost(tier, result.input_tokens, result.output_tokens)
                if (
                    tier == initial
                    and tier == "fast"
                    and row["policy"] == "learned_cascade_router"
                    and escalate(result.text, result.truncated, schema)
                ):
                    with tracer.start_as_current_span("cascade.escalate"):
                        skip_retry = True
                        row["reason"] += "/verifier"
                    # Skip the retry on a successful transport with bad content.
                    continue
                reply = result
                break
            if not reply:
                raise HTTPException(503, "No healthy upstream")
        with tracer.start_as_current_span("guardrail.output"):
            if redact(reply.text)[1] or not valid(reply.text, schema):
                raise HTTPException(502, "Unsafe or invalid upstream response")
            row["output"] = reply.text
            row["saved_usd"] = cost("strong", reply.input_tokens, reply.output_tokens) - row["cost_usd"]
            if use_cache and row["cache"] == "miss" and not row["escalated"] and not reply.truncated:
                t.cache.put(namespace, prompt, reply)
        mirror = os.getenv("SHADOW_MODEL", "")
        if (
            mirror in MODELS
            and mirror != row["tier"]
            and random.random() < float(os.getenv("SHADOW_RATE", "0"))
        ):
            task = asyncio.create_task(
                shadow(t, entry, row["id"], body, msgs, schema, reply.text, estimate, mirror)
            )
            tasks.add(task)
            task.add_done_callback(tasks.discard)
        return reply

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
                reply = await pipeline(body, request, t, row, t.limits.admit())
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
                logging.getLogger("uvicorn.error").info(
                    json.dumps({k: row[k] for k in ("id", "status", "tier", "latency_ms")})
                )
        return completion(row, reply, body.stream)

    return app
