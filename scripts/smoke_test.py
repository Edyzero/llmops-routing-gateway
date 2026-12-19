"""Run the actual ASGI stack offline with no listening socket."""

from app.api.gateway import create_app
from fastapi.testclient import TestClient

with TestClient(create_app("sqlite:///:memory:", mode="fixture")) as client:
    client.headers["X-API-Key"] = "strata-local"
    for status in ("miss", "exact"):
        r = client.post(
            "/v1/chat/completions", json={"messages": [{"role": "user", "content": "What is 15% of 200?"}]}
        )
        r.raise_for_status()
        assert r.headers["X-Gateway-Cache-Status"] == status
        assert r.json()["choices"][0]["message"]["content"] == "30"
        trace = client.get("/api/v1/traces/" + r.headers["X-Gateway-Trace-Id"]).json()
        assert trace["spans"]
    print("PASS · chat, cache, persisted OpenTelemetry spans")
