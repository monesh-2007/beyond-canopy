"""API tests for the Ghost Population Intelligence FastAPI backend."""

from __future__ import annotations

import base64
import hashlib

import pytest
from fastapi.testclient import TestClient

from backend.api.app import app
from backend.auth import (
    MAX_LOGIN_ATTEMPTS,
    PASSWORD_HASH_ITERATIONS,
    get_auth_settings,
    start_login_attempt,
)


@pytest.fixture
def client(tmp_path, monkeypatch):
    email = "researcher@example.test"
    password = "test-login-password"
    salt = "test-fixture-salt"
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), PASSWORD_HASH_ITERATIONS
    )
    encoded_digest = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")

    monkeypatch.setenv("AUTH_EMAIL", email)
    monkeypatch.setenv(
        "AUTH_PASSWORD_HASH",
        f"pbkdf2_sha256${PASSWORD_HASH_ITERATIONS}${salt}${encoded_digest}",
    )
    monkeypatch.setenv("AUTH_SECRET_KEY", "test-session-secret-key-that-is-long-enough")
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "false")
    monkeypatch.setenv("AUTH_SESSION_DB", str(tmp_path / "auth.sqlite3"))

    with TestClient(app) as test_client:
        login = test_client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )
        assert login.status_code == 200
        yield test_client


def test_health_and_overview(client) -> None:
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "ok"
    assert body["label_isolation"] == "STRICTLY_LABEL_FREE"
    assert body["sites_count"] == 120
    assert body["species_count"] == 10

    r_ov = client.get("/api/overview")
    assert r_ov.status_code == 200
    ov = r_ov.json()
    assert len(ov["wave_summary"]) == 4
    assert "ghost_candidate_low_detectability" in ov["status_breakdown"]


def test_dynamic_ranking_budgets(client) -> None:
    for budget in (0, 20, 40, 80):
        response = client.get(f"/api/ranking?budget={budget}")
        assert response.status_code == 200
        data = response.json()
        assert data["selected_total_cost"] <= budget
        assert len(data["sites"]) == 120


def test_site_detail_and_coefficients(client) -> None:
    response = client.get("/api/sites/SITE-115")
    assert response.status_code == 200
    detail = response.json()
    assert detail["site"]["site_id"] == "SITE-115"
    assert len(detail["trajectories_w0_w3"]) == 10
    assert len(detail["wave_units"]) == 40

    coefficients = client.get("/api/coefficients")
    assert coefficients.status_code == 200
    assert len(coefficients.json()["psi_coefficients"]) > 0
    assert len(coefficients.json()["p_coefficients"]) > 0


def test_authentication_protects_apis_and_logout_revokes_session(client) -> None:
    assert client.get("/api/auth/session").json() == {"authenticated": True}
    assert client.cookies.get("gpi_session")

    client.cookies.clear()
    protected = client.get("/api/overview")
    assert protected.status_code == 401
    assert protected.json()["detail"] == "Authentication required."

    wrong_email = client.post(
        "/api/auth/login",
        json={"email": "other@example.test", "password": "test-login-password"},
    )
    wrong_password = client.post(
        "/api/auth/login",
        json={"email": "researcher@example.test", "password": "incorrect"},
    )
    assert wrong_email.status_code == 401
    assert wrong_password.status_code == 401
    assert wrong_email.json() == wrong_password.json()

    login = client.post(
        "/api/auth/login",
        json={"email": "researcher@example.test", "password": "test-login-password"},
    )
    assert login.status_code == 200
    assert "httponly" in login.headers["set-cookie"].lower()
    assert "samesite=lax" in login.headers["set-cookie"].lower()
    assert client.get("/api/health").status_code == 200

    logout = client.post("/api/auth/logout")
    assert logout.status_code == 204
    assert client.get("/api/auth/session").json() == {"authenticated": False}
    assert client.get("/api/health").status_code == 401


def test_apis_fail_closed_when_auth_is_not_configured(client, monkeypatch) -> None:
    client.cookies.clear()
    monkeypatch.delenv("AUTH_PASSWORD_HASH")

    response = client.get("/api/overview")

    assert response.status_code == 503
    assert "not configured" in response.json()["detail"].lower()


def test_login_attempts_are_rate_limited_per_client(client) -> None:
    settings = get_auth_settings()
    for _ in range(MAX_LOGIN_ATTEMPTS):
        assert start_login_attempt(settings, "198.51.100.10")
    assert not start_login_attempt(settings, "198.51.100.10")
    assert start_login_attempt(settings, "198.51.100.11")
