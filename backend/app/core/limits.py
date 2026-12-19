"""UTC daily reservations survive restarts. Single event loop, no await within transactions."""

import time
from collections import deque
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select

from app.db import usage
from app.providers import cost


class Limits:
    def __init__(self, store, name, settings):
        self.store = store
        self.name = name
        self.settings = dict(rpm=600, tpm=2_000_000, daily_tokens=10_000_000, daily_usd=50.0) | settings
        self.window: deque[list[float]] = deque()

    def admit(self):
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
            row = c.execute(select(usage).filter_by(**key)).first()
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
        if sum(x[1] for x in self.window) + inp + out > self.settings["tpm"]:
            raise HTTPException(429, "Token limit")
        day = str(datetime.now(UTC).date())
        amount = cost(tier, inp, out)
        self.update(day, inp + out, amount)
        entry[1] += inp + out

        def settle(i=0, o=0):
            entry[1] += i + o - inp - out
            self.update(day, i + o - inp - out, cost(tier, i, o) - amount)

        return settle
