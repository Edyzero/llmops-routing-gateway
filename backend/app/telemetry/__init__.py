"""Flush a request's sanitized spans in one transaction when the root ends."""

import os
from collections import defaultdict
from typing import Any

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    SpanExporter,
    SpanExportResult,
)

from app.db import spans


class SQLAlchemySpanExporter(SpanExporter):
    def __init__(self, store):
        self.store = store
        self.pending: dict[str, list[dict[str, Any]]] = defaultdict(list)

    def export(self, batch):
        for span in batch:
            tid = f"{span.context.trace_id:032x}"
            self.pending[tid].append(
                dict(
                    id=f"{span.context.span_id:016x}",
                    trace_id=tid,
                    parent=f"{span.parent.span_id:016x}" if span.parent else None,
                    name=span.name,
                    start=span.start_time / 1e9,
                    duration_ms=(span.end_time - span.start_time) / 1e6,
                )
            )
            if span.name == "gateway.request":
                with self.store.engine.begin() as c:
                    c.execute(spans.insert(), self.pending.pop(tid))
        return SpanExportResult.SUCCESS


def tracing(store):
    provider = TracerProvider(shutdown_on_exit=False)
    provider.add_span_processor(SimpleSpanProcessor(SQLAlchemySpanExporter(store)))
    if endpoint := os.getenv("OTLP_ENDPOINT"):
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
    return provider
