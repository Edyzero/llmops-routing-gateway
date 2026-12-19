import pytest
from app.api.gateway import create_app
from app.core.window import SharedWindow
from fastapi import HTTPException
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError


def test_refuse_unsafe_staging(monkeypatch):
    monkeypatch.setenv("STRATA_STAGE", "staging")
    with pytest.raises(RuntimeError, match="private tenant"):
        create_app("sqlite:///:memory:")


def test_default_readiness():
    with TestClient(create_app("sqlite:///:memory:")) as client:
        assert client.get("/ready").json() == {"status": "ready"}


def test_shared_window_fails_closed():
    class Failed:
        def eval(self, *args):
            raise ConnectionError()

    window = SharedWindow(Failed(), "test", {"rpm": 1, "tpm": 10})
    with pytest.raises(HTTPException) as error:
        window.admit()
    assert error.value.status_code == 503
