"""Live ASGI test of the verifier under a deliberately constrained fast upstream."""

import argparse
import asyncio
import json
from pathlib import Path

import httpx
from app.api.gateway import create_app
from app.providers import Provider

from evaluation.capture import inventory
from evaluation.verify import grade


class Constrained(Provider):
    """Emulate a provider enforcing a lower per-call generation cap."""

    fast_cap = 256

    async def invoke(self, tier, messages, temperature, max_tokens, schema=None):
        return await super().invoke(
            tier,
            messages,
            temperature,
            min(max_tokens, self.fast_cap) if tier == "fast" else max_tokens,
            schema,
        )


async def run(path: Path):
    provider = Constrained("ollama")
    app = create_app("sqlite:///:memory:", provider=provider, tenants={"drill": {"name": "drill"}})
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"X-API-Key": "drill", "X-Cache-Bypass": "true"},
        ) as c,
    ):
        rows = [r for r in inventory("eval") if r["id"] in {"json-101", "json-104", "json-105", "json-108"}]
        results = []
        for cap in (256, 12):
            provider.fast_cap = cap
            for r in rows:
                payload = {
                    "model": "learned_cascade_router",
                    "max_tokens": 256,
                    "messages": [{"role": "user", "content": r["prompt"]}],
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": "ticket", "schema": r["schema"]},
                    },
                }
                response = await c.post("/v1/chat/completions", json=payload)
                trace = (await c.get("/api/v1/traces/" + response.headers["x-gateway-trace-id"])).json()
                results.append(
                    {
                        "id": r["id"],
                        "fast_cap": cap,
                        "status": response.status_code,
                        "passed": grade(r, trace["output"]),
                        "stages": [s["name"] for s in trace["spans"]],
                        "output": trace["output"],
                        "tier": trace["tier"],
                        "reason": trace["reason"],
                        "tokens": trace["tokens"],
                        "cost_usd": trace["cost_usd"],
                        "latency_ms": round(trace["latency_ms"], 3),
                    }
                )
                print(r["id"], cap, response.status_code, trace["reason"], flush=True)
        with path.open("x", encoding="utf8", newline="\n") as out:
            print(json.dumps(results, indent=2), file=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    asyncio.run(run(parser.parse_args().path))
