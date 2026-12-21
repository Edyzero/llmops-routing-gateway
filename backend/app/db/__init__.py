"""SQL storage for traces, spans, per-tenant usage, policies and shadow results."""

from sqlalchemy import JSON, Column, Float, Integer, MetaData, String, Table, create_engine, event, select
from sqlalchemy.pool import StaticPool

metadata = MetaData()
traces = Table(
    "traces",
    metadata,
    Column("id", String, primary_key=True),
    Column("tenant", String, index=True),
    Column("created", String, index=True),
    Column("data", JSON, nullable=False),
)
spans = Table(
    "spans",
    metadata,
    Column("id", String, primary_key=True),
    Column("trace_id", String, index=True),
    Column("parent", String),
    Column("name", String),
    Column("start", Float),
    Column("duration_ms", Float),
)
usage = Table(
    "usage",
    metadata,
    Column("tenant", String, primary_key=True),
    Column("day", String, primary_key=True),
    Column("tokens", Integer),
    Column("usd", Float),
)
policies = Table(
    "policies",
    metadata,
    Column("tenant", String, primary_key=True),
    Column("policy", String),
    Column("threshold", Float),
)
shadows = Table(
    "shadows",
    metadata,
    Column("trace_id", String, primary_key=True),
    Column("tier", String),
    Column("matched", Integer),
    Column("candidate", String),
)


class Store:
    def __init__(self, url):
        self.engine = create_engine(
            url,
            **(
                {"connect_args": {"check_same_thread": False}, "poolclass": StaticPool}
                if url.endswith(":memory:")
                else {}
            ),
        )
        if url.startswith("sqlite"):

            @event.listens_for(self.engine, "connect")
            def wal(conn, _):
                conn.execute("PRAGMA journal_mode=WAL")

        metadata.create_all(self.engine)

    def save(self, row):
        with self.engine.begin() as c:
            c.execute(
                traces.insert().values(id=row["id"], tenant=row["tenant"], created=row["created"], data=row)
            )

    def recent(self, tenant):
        with self.engine.connect() as c:
            return list(
                c.scalars(
                    select(traces.c.data)
                    .where(traces.c.tenant == tenant)
                    .order_by(traces.c.created.desc())
                    .limit(500)
                )
            )

    def detail(self, tenant, tid):
        with self.engine.connect() as c:
            row = c.scalar(select(traces.c.data).filter_by(id=tid, tenant=tenant))
            if not row:
                return None
            stages = (
                c.execute(
                    select(spans).filter_by(trace_id=tid).order_by(spans.c.start, spans.c.parent.is_not(None))
                )
                .mappings()
                .all()
            )
            row["spans"] = [dict(s, start_ms=(s.start - stages[0].start) * 1000) for s in stages]
            return row
