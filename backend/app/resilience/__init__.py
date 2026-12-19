"""Single event-loop circuit breaker. One in-flight recovery probe per tier."""

import asyncio
import time

from app.providers import UpstreamError


class Breaker:
    def __init__(self, threshold: int = 3, cooldown: float = 10):
        self.threshold = threshold
        self.cooldown = cooldown
        self.failures = 0
        self.until = 0.0
        self.probing = False

    @property
    def state(self) -> str:
        if not self.until:
            return "CLOSED"
        return "OPEN" if time.monotonic() < self.until else "HALF_OPEN"

    def allow(self) -> bool:
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN" or self.probing:
            return False
        self.probing = True
        return True

    def success(self) -> None:
        if self.until and not self.probing:
            return
        self.failures = 0
        self.until = 0
        self.probing = False

    def failure(self) -> None:
        self.failures += 1
        if self.probing or self.failures >= self.threshold:
            self.until = time.monotonic() + self.cooldown
            self.probing = False


async def inject(fault: str) -> None:
    if fault == "latency":
        await asyncio.sleep(3)
    elif fault == "timeout":
        await asyncio.sleep(0.1)
        raise UpstreamError("injected timeout")
    elif fault in ("429", "503", "bad_json"):
        raise UpstreamError("injected " + fault)
