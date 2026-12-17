"""Settings → Brain: save a Gemini key, switch to Gemini and back."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ultron.server import ultron_brain as b

H = {"origin": "http://localhost:5173", "host": "localhost"}
JSON = {**H, "content-type": "application/json"}
KEY = "AIzaSyTestKey_0123456789abcdefghijklmn"


class _Resp:
    def __init__(self, status: int) -> None:
        self.status_code = status


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setattr("ultron.core.paths.get_config_dir", lambda: tmp_path)
    # setenv+delenv registers the restore, so os.environ writes can't leak
    for name in ("ULTRON_PROVIDER", "GEMINI_API_KEY"):
        monkeypatch.setenv(name, "x")
        monkeypatch.delenv(name)
    monkeypatch.setattr(
        "ultron.server.cloud_router._CLOUD_ENV_FILE", tmp_path / "cloud-keys.env"
    )
    app = FastAPI()
    app.include_router(b.ultron_router)
    return TestClient(app), tmp_path / "cloud-keys.env"


def test_saves_key_and_routes_to_gemini(client, monkeypatch):
    c, env = client
    monkeypatch.setattr(b.httpx, "get", lambda *a, **k: _Resp(200))
    assert c.get("/v1/ultron/brain", headers=H).json() == {
        "provider": "default",
        "gemini_key_set": False,
    }
    r = c.post(
        "/v1/ultron/brain", headers=JSON, json={"provider": "gemini", "key": KEY}
    )
    assert r.status_code == 200 and r.json()["provider"] == "gemini"
    text = env.read_text()
    assert f"GEMINI_API_KEY={KEY}" in text and "ULTRON_PROVIDER=gemini" in text
    # Live, no restart: the very next request goes to Gemini with the key.
    url, headers, model = b._endpoint(b.CLOUD_MODEL)
    assert url.startswith("https://generativelanguage.googleapis.com/")
    assert headers == {"Authorization": f"Bearer {KEY}"}
    assert model == b.PROVIDERS["gemini"][2]
    # The key itself is never sent back to the page.
    got = c.get("/v1/ultron/brain", headers=H).json()
    assert got == {"provider": "gemini", "gemini_key_set": True}


def test_switch_back_keeps_the_saved_key(client, monkeypatch):
    c, env = client
    monkeypatch.setattr(b.httpx, "get", lambda *a, **k: _Resp(200))
    c.post("/v1/ultron/brain", headers=JSON, json={"provider": "gemini", "key": KEY})
    assert (
        c.post(
            "/v1/ultron/brain", headers=JSON, json={"provider": "default"}
        ).status_code
        == 200
    )
    assert "ULTRON_PROVIDER" not in env.read_text() and KEY in env.read_text()
    assert b._endpoint(b.CLOUD_MODEL)[0] == f"{b.OMNIROUTE}/v1/chat/completions"
    # Re-enable later with no new paste: the saved key is reused.
    assert (
        c.post(
            "/v1/ultron/brain", headers=JSON, json={"provider": "gemini"}
        ).status_code
        == 200
    )


def test_rejects_bad_keys_and_injection(client, monkeypatch):
    c, env = client
    monkeypatch.setattr(b.httpx, "get", lambda *a, **k: _Resp(200))
    for bad in (
        "short",
        "a" * 30 + "\nOPENAI_API_KEY=evil",
        "has space " + "a" * 30,
        "a" * 30 + '"',
    ):
        r = c.post(
            "/v1/ultron/brain", headers=JSON, json={"provider": "gemini", "key": bad}
        )
        assert r.status_code == 400, bad
    assert not env.exists()  # nothing written
    # No key anywhere yet: asking to "use Gemini" with an empty box is refused.
    assert (
        c.post(
            "/v1/ultron/brain", headers=JSON, json={"provider": "gemini"}
        ).status_code
        == 400
    )
    assert (
        c.post("/v1/ultron/brain", headers=JSON, json={"provider": "other"}).status_code
        == 400
    )


def test_google_rejecting_the_key_saves_nothing(client, monkeypatch):
    c, env = client
    monkeypatch.setattr(b.httpx, "get", lambda *a, **k: _Resp(400))
    r = c.post(
        "/v1/ultron/brain", headers=JSON, json={"provider": "gemini", "key": KEY}
    )
    assert r.status_code == 400
    assert not env.exists()
    assert b._endpoint(b.CLOUD_MODEL)[0] == f"{b.OMNIROUTE}/v1/chat/completions"


def test_foreign_origin_and_non_json_are_refused(client, monkeypatch):
    c, env = client
    monkeypatch.setattr(b.httpx, "get", lambda *a, **k: _Resp(200))
    evil = {
        "origin": "https://evil.example",
        "host": "localhost",
        "content-type": "application/json",
    }
    assert (
        c.post(
            "/v1/ultron/brain", headers=evil, json={"provider": "gemini", "key": KEY}
        ).status_code
        == 403
    )
    # A cross-site form only sends text/plain: refused (415 or 422), nothing saved.
    plain = {**H, "content-type": "text/plain"}
    body = '{"provider": "gemini", "key": "%s"}' % KEY
    assert c.post("/v1/ultron/brain", headers=plain, content=body).status_code in (
        415,
        422,
    )
    assert not env.exists()
