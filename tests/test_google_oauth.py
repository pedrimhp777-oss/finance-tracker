import os

import pytest

from app import config


def test_google_login_not_configured(client):
    # Sem credenciais, a rota responde 503 em vez de redirecionar.
    r = client.get("/auth/google/login", follow_redirects=False)
    assert r.status_code == 503


def test_google_callback_invalid_state(client):
    r = client.get("/auth/google/callback?code=x&state=invalid", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert "google_error=invalid_state" in r.headers.get("location", "")


def test_google_callback_missing_code(client):
    r = client.get("/auth/google/callback", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert "google_error=invalid_state" in r.headers.get("location", "")


def test_google_login_redirects_when_configured(client, monkeypatch):
    monkeypatch.setattr(config, "GOOGLE_CLIENT_ID", "cid")
    monkeypatch.setattr(config, "GOOGLE_CLIENT_SECRET", "csec")
    monkeypatch.setattr(
        config, "GOOGLE_REDIRECT_URI", "https://api.example.com/auth/google/callback"
    )
    # config.google_oauth_configured is a function reading module globals
    r = client.get("/auth/google/login", follow_redirects=False)
    assert r.status_code in (302, 307)
    loc = r.headers.get("location", "")
    assert loc.startswith("https://accounts.google.com/o/oauth2/v2/auth")
    assert "client_id=cid" in loc
    assert (
        "redirect_uri=https%3A%2F%2Fapi.example.com%2Fauth%2Fgoogle%2Fcallback" in loc
    )
