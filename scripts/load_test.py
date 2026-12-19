"""Repeatable in-process HTTP load with real DB, fault injection and a deterministic model."""

import asyncio
import tempfile
from pathlib import Path
from time import perf_counter

import httpx
import numpy as np
from app.api.gateway import ROOT, create_app


async def run():
    with tempfile.TemporaryDirectory() as d:
        app = create_app(f"sqlite:///{Path(d).as_posix()}/load.db", mode="fixture", chaos=True, cooldown=1)
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app),
                base_url="http://load",
                headers={"X-API-Key": "strata-local"},
            ) as c,
        ):
            lock = asyncio.Semaphore(8)

            async def one(bypass=True, model="static_strong"):
                async with lock:
                    start = perf_counter()
                    res = await c.post(
                        "/v1/chat/completions",
                        headers={"X-Cache-Bypass": str(bypass).lower()},
                        json={
                            "model": model,
                            "messages": [{"role": "user", "content": "What is 15% of 200?"}],
                        },
                    )
                    elapsed = 1000 * (perf_counter() - start)
                    res.raise_for_status()
                    if not bypass:
                        assert res.headers["x-gateway-cache-status"] == "exact"
                    return elapsed, res.headers["x-gateway-model-used"]

            await c.post(
                "/v1/chat/completions",
                json={
                    "model": "static_strong",
                    "messages": [{"role": "user", "content": "What is 15% of 200?"}],
                },
            )
            lines = [
                "# In-process HTTP load and outage drill",
                "",
                "Windows · Python 3.12 · SQLite WAL · 8 concurrent callers · 120 completions per phase. ASGITransport includes routing, validation, trace export and persistence. No network or GPU. Strong fixture sleeps 20 ms. One warmup before timing.",
                "",
                "|Phase|RPS|p50 ms|p95 ms|p99 ms|",
                "|---|---:|---:|---:|---:|",
            ]
            medians = []
            for bypass in [True, False]:
                start = perf_counter()
                results = await asyncio.gather(*(one(bypass) for _ in range(120)))
                rate = 120 / (perf_counter() - start)
                p50, p95, p99 = np.percentile([x[0] for x in results], [50, 95, 99])
                medians.append(p50)
                lines.append(f"|{'Bypass' if bypass else 'Exact'}|{rate:.1f}|{p50:.2f}|{p95:.2f}|{p99:.2f}|")

            async def state():
                return (await c.get("/api/v1/state")).json()["breakers"]["fast"]

            async def fault(name):
                (await c.post("/api/v1/config", json={"tier": "fast", "fault": name})).raise_for_status()

            await fault("503")
            start = perf_counter()
            for i in range(10):
                ms, model = await one(True, "static_fast")
                assert model == "deepseek-r1:14b"
                if i == 0:
                    first = ms
                if i == 1:
                    assert await state() == "OPEN"
                    opened = perf_counter()
            await fault("none")
            while await state() == "OPEN":
                await asyncio.sleep(0.02)
            assert await state() == "HALF_OPEN"
            assert (await one(True, "static_fast"))[1] == "llama3.2:latest"
            assert await state() == "CLOSED"
            recovered = perf_counter()
            lines += [
                "",
                f"Median speedup {medians[0] / medians[1]:.2f}×. Ten consecutive requests survived injected fast-tier 503s via strong fallback. First failover completed in {first:.1f} ms. Observed OPEN after two requests (three failed attempts) at {(opened - start) * 1000:.1f} ms. Observed HALF_OPEN then successful CLOSED probe {(recovered - opened) * 1000:.1f} ms after observing OPEN. Cooldown set to one second. Polls include state retrieval time.",
            ]
            report = "\n".join(lines) + "\n"
            (ROOT / "reports/load_and_chaos_report.md").write_text(report, encoding="utf8")
            print(report)


if __name__ == "__main__":
    asyncio.run(run())
