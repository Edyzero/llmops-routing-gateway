"""Tenant-scoped read models and policy controls."""

import json

from fastapi import Depends, HTTPException
from fastapi.responses import JSONResponse

from app.api.contracts import Config
from app.core.tenants import Tenant
from app.db import policies


def install_controls(app, auth, service, reports_dir):
    provider = service.provider
    store = service.store
    embedding = service.embedding
    enabled = service.chaos
    breakers = service.breakers
    faults = service.faults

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
        file = reports_dir / "pareto_benchmark.json"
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
