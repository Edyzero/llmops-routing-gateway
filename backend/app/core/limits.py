"""Track rolling minute limits locally or in Redis and reserve daily budgets in SQL."""

import time
from collections import deque
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.core.window import SharedWindow
from app.db import usage
from app.providers import cost


class Limits:
    def __init__(self, store, name, settings, redis=None):
        self.store = store
        self.name = name
        self.settings = dict(rpm=600, tpm=2_000_000, daily_tokens=10_000_000, daily_usd=50.0) | settings
        self.window: deque[list[float]] = deque()
        self.shared = SharedWindow(redis, name, self.settings) if redis is not None else None

    def admit(self):
        if self.shared:
            return self.shared.admit()
        now = time.monotonic()
        while self.window and self.window[0][0] <= now - 60:
            self.window.popleft()
        if len(self.window) >= self.settings["rpm"]:
            raise HTTPException(429, "Request limit")
        entry = [now, 0.0]
        self.window.append(entry)
        return entry

    def update(self, day, tokens=0, usd=0):
        key = dict(tenant=self.name, day=day)
        with self.store.engine.begin() as c:
            stmt_read = select(usage).filter_by(**key)
            if c.dialect.name == "postgresql" and (tokens or usd):
                # Create the tenant-day row before locking it, even on the first request.
                c.execute(pg_insert(usage).values(**key, tokens=0, usd=0).on_conflict_do_nothing())
                stmt_read = stmt_read.with_for_update()
            row = c.execute(stmt_read).first()
            total = (row.tokens if row else 0) + tokens
            spend = (row.usd if row else 0) + usd
            if tokens > 0 and (total > self.settings["daily_tokens"] or spend > self.settings["daily_usd"]):
                raise HTTPException(402, "Daily budget exceeded")
            if tokens or usd:
                stmt = usage.update().filter_by(**key) if row else usage.insert().values(**key)
                c.execute(stmt.values(tokens=total, usd=spend))
        return dict(used_tokens=total, spent_usd=spend)

    def snapshot(self):
        return self.settings | self.update(str(datetime.now(UTC).date()))

    def reserve(self, entry, tier, inp, out):
        if self.shared:
            self.shared.adjust(entry, inp + out)
        elif sum(x[1] for x in self.window) + inp + out > self.settings["tpm"]:
            raise HTTPException(429, "Token limit")
        day = str(datetime.now(UTC).date())
        amount = cost(tier, inp, out)
        try:
            self.update(day, inp + out, amount)
        except Exception:
            if self.shared:
                self.shared.adjust(entry, -inp - out, settle=True)
            raise
        if not self.shared:
            entry[1] += inp + out

        # Charge the original reservation day even if inference crosses midnight UTC.
        def settle(i=0, o=0):
            self.update(day, i + o - inp - out, cost(tier, i, o) - amount)
            if self.shared:
                self.shared.adjust(entry, i + o - inp - out, settle=True)
            else:
                entry[1] += i + o - inp - out

        return settle
