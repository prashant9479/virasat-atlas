"""One-click demo researcher: off by default, and only works when the environment turns it on."""
from pydantic import SecretStr

from app.core.config import settings

API = "/api/v1"


def test_demo_login_is_hidden_when_off(client, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", False)
    assert client.get(f"{API}/auth/demo-status").status_code == 404
    assert client.post(f"{API}/auth/demo-login").status_code == 404


def test_demo_login_needs_a_password_even_when_on(client, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "DEMO_RESEARCHER_PASSWORD", SecretStr(""))
    assert client.post(f"{API}/auth/demo-login").status_code == 404


def test_demo_login_returns_a_researcher_session(client, monkeypatch):
    monkeypatch.setattr(settings, "DEMO_MODE", True)
    monkeypatch.setattr(settings, "DEMO_RESEARCHER_EMAIL", "demo-judge@virasat.local")
    monkeypatch.setattr(settings, "DEMO_RESEARCHER_PASSWORD", SecretStr("a-test-password-1"))
    assert client.get(f"{API}/auth/demo-status").status_code == 200
    first = client.post(f"{API}/auth/demo-login")
    assert first.status_code == 200 and first.json()["access_token"]
    # a researcher can open the archive library; a second click works too
    token = first.json()["access_token"]
    assert client.get(f"{API}/archive", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.post(f"{API}/auth/demo-login").status_code == 200
