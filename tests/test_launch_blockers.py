"""
Launch-blocker regressions found by the pre-launch review (Nov 2026).

B1: with no PIN set, nothing on the PC may obtain a token or change setup without the per-launch
    local token that only the desktop app (or the standalone launcher) knows.
"""

import pytest
from fastapi.testclient import TestClient

from api.server import app
from core.security import PIN_FILE, owner_auth


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def no_pin():
    """Guarantee the first-run state (no owner PIN) for the duration of a test."""
    backup = PIN_FILE.read_text(encoding="utf-8") if PIN_FILE.exists() else None
    if backup is not None:
        PIN_FILE.unlink()
    yield
    if backup is not None:
        PIN_FILE.write_text(backup, encoding="utf-8")
    elif PIN_FILE.exists():
        PIN_FILE.unlink()


@pytest.fixture
def local_token(monkeypatch):
    token = "a" * 64
    monkeypatch.setenv("JARVIS_LOCAL_TOKEN", token)
    return token


# ─── B1: no PIN must not mean "anyone is the owner" ─────────────────────────────

def test_verify_pin_fails_closed_without_a_pin(no_pin):
    assert owner_auth.verify_pin("anything") is False
    assert owner_auth.verify_pin("") is False


def test_login_without_pin_is_refused(client, no_pin):
    resp = client.post("/auth/login", json={"pin": "1234"})
    assert resp.status_code == 401
    assert "desktop" in resp.json()["detail"].lower()


def test_first_pin_cannot_be_set_without_a_session(client, no_pin):
    resp = client.post("/auth/set-pin", json={"new_pin": "4321", "confirm_pin": "4321"})
    assert resp.status_code == 401
    assert not PIN_FILE.exists()


def test_onboarding_configure_requires_a_session(client, no_pin):
    resp = client.post("/onboarding/configure", json={"gemini_api_key": "attacker-key"})
    assert resp.status_code == 401


def test_onboarding_diagnostics_requires_a_session(client, no_pin):
    assert client.get("/onboarding/diagnostics").status_code == 401


def test_desktop_local_token_still_signs_in(client, no_pin, local_token):
    resp = client.post("/auth/local", json={"token": local_token})
    assert resp.status_code == 200
    bearer = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    # ...and that session can finish setup and set the first PIN.
    assert client.get("/onboarding/diagnostics", headers=bearer).status_code == 200
    assert client.post("/auth/set-pin", json={"new_pin": "4321", "confirm_pin": "4321"}, headers=bearer).status_code == 200
    assert PIN_FILE.exists()


def test_wrong_local_token_is_refused(client, local_token):
    assert client.post("/auth/local", json={"token": "b" * 64}).status_code == 401


def test_standalone_launch_generates_a_local_token(monkeypatch):
    from api.auth import ensure_local_token

    monkeypatch.delenv("JARVIS_LOCAL_TOKEN", raising=False)
    token = ensure_local_token()
    assert len(token) >= 32
    assert ensure_local_token() == token  # stable for the life of the process
