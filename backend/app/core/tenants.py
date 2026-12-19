from sqlalchemy import select

from app.cache import Cache
from app.core.limits import Limits
from app.db import policies


class Tenant:
    def __init__(self, store, name, settings, embedding, redis=None):
        self.name = name
        self.block = settings.get("injection", "BLOCK") != "LOG_ONLY"
        self.admin = settings.get("admin", False)
        self.limits = Limits(store, name, settings.get("quota", {}), redis)
        self.cache = Cache(embedding=embedding)
        with store.engine.connect() as c:
            row = c.execute(select(policies).filter_by(tenant=name)).first()
        self.policy = row.policy if row else "heuristic_router"
        self.threshold = row.threshold if row else 0.94
