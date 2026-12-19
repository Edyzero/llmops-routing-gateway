"""Execute a policy without coupling inference to HTTP response transport."""

import asyncio
import json
import os
import random

from fastapi import HTTPException

from app.db import shadows
from app.guardrails import injection, redact, valid
from app.providers import MODELS, UpstreamError, cost
from app.resilience import Breaker, inject
from app.routing import escalate


class Inference:
    def __init__(self, store, provider, tracer, router, embedding, chaos, cooldown):
        self.store = store
        self.provider = provider
        self.tracer = tracer
        self.router = router
        self.embedding = embedding
        self.chaos = chaos
        self.breakers = {tier: Breaker(cooldown=cooldown) for tier in ("fast", "code", "strong")}
        self.faults = dict.fromkeys(self.breakers, "none")
        self.tasks: set[asyncio.Task] = set()

    async def close(self):
        if self.tasks:
            await asyncio.gather(*self.tasks, return_exceptions=True)
        await self.provider.close()

    async def shadow(self, t, entry, tid, body, msgs, schema, answer, estimate, tier):
        try:
            settle = t.limits.reserve(entry, tier, estimate, body.max_tokens)
        except HTTPException:
            return
        try:
            result = await self.provider.invoke(tier, msgs, body.temperature, body.max_tokens, schema)
        except UpstreamError:
            settle()
            return
        settle(result.input_tokens, result.output_tokens)
        with self.store.engine.begin() as c:
            c.execute(
                shadows.insert().values(
                    trace_id=tid,
                    tier=tier,
                    matched=int(answer == result.text),
                    candidate=redact(result.text)[0],
                )
            )

    async def run(self, body, headers, t, row, entry):
        with self.tracer.start_as_current_span("guardrail.input"):
            msgs = []
            for m in body.messages:
                text, bindings = redact(m.content)
                row["pii_redacted"] |= bool(bindings)
                row["injection"] |= injection(m.content)
                msgs.append(dict(role="system" if m.role == "developer" else m.role, content=text))
            prompt = msgs[-1]["content"]
            row["input"] = "\n".join(m["content"] for m in msgs)
            if (row["injection"] and t.block) or (
                row["pii_redacted"] and headers.get("x-block-pii") == "true"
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

        with self.tracer.start_as_current_span("router.classify"):
            initial, row["reason"] = self.router.choose(row["policy"], prompt)
            row["tier"] = initial

        with self.tracer.start_as_current_span("cache.lookup"):
            use_cache = not (
                row["pii_redacted"]
                or row["injection"]
                or body.temperature > 0.3
                or headers.get("x-cache-bypass", "").lower() == "true"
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
                breaker = self.breakers[tier]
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
                    with self.tracer.start_as_current_span("upstream.invoke") as span:
                        span.set_attribute("tier", tier)
                        await inject(self.faults[tier])
                        result = await self.provider.invoke(
                            tier, msgs, body.temperature, body.max_tokens, schema
                        )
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
                    with self.tracer.start_as_current_span("cascade.escalate"):
                        skip_retry = True
                        row["reason"] += "/verifier"
                    # Skip the retry on a successful transport with bad content.
                    continue
                reply = result
                break
            if not reply:
                raise HTTPException(503, "No healthy upstream")
        with self.tracer.start_as_current_span("guardrail.output"):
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
                self.shadow(t, entry, row["id"], body, msgs, schema, reply.text, estimate, mirror)
            )
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
        return reply
