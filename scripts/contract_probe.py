"""Exploratory post-hoc intervention. Never replaces primary benchmark rows."""

import asyncio
import json
from time import perf_counter

import httpx
from app.api.gateway import ROOT, create_app

from evaluation.capture import inventory


async def run():
    app = create_app("sqlite:///:memory:", mode="ollama")
    schema = {
        "type": "object",
        "properties": {"answer": {"type": "number"}},
        "required": ["answer"],
        "additionalProperties": False,
    }
    results = []
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"X-API-Key": "strata-local", "X-Cache-Bypass": "true"},
        ) as client,
    ):
        for row in inventory("eval"):
            if row["category"] != "math":
                continue
            prompt = (
                row["prompt"].removesuffix(" Return just the number.")
                + ' Return JSON with the numeric field "answer".'
            )
            start = perf_counter()
            response = await client.post(
                "/v1/chat/completions",
                json={
                    "model": "static_fast",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 256,
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {"name": "number", "schema": schema},
                    },
                },
            )
            elapsed = 1000 * (perf_counter() - start)
            response.raise_for_status()
            answer = json.loads(response.json()["choices"][0]["message"]["content"])["answer"]
            results.append(
                {
                    "id": row["id"],
                    "answer": answer,
                    "expected": row["expected"],
                    "correct": answer == row["expected"],
                    "ms": round(elapsed, 3),
                }
            )
    print(sum(x["correct"] for x in results), "/", len(results))
    (ROOT / "reports/contract_probe.json").write_bytes((json.dumps(results, indent=2) + "\n").encode())


if __name__ == "__main__":
    asyncio.run(run())
