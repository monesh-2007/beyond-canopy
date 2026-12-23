from fastapi.testclient import TestClient

from backend.api import app as api_module


def test_root_serves_frontend_index(monkeypatch, tmp_path) -> None:
    (tmp_path / "index.html").write_text("<main>Hosted app</main>", encoding="utf-8")
    monkeypatch.setattr(api_module, "FRONTEND_DIST_DIR", tmp_path)

    response = TestClient(api_module.app).get("/")

    assert response.status_code == 200
    assert response.text == "<main>Hosted app</main>"


def test_client_route_falls_back_to_frontend_index(monkeypatch, tmp_path) -> None:
    (tmp_path / "index.html").write_text("<main>Hosted app</main>", encoding="utf-8")
    monkeypatch.setattr(api_module, "FRONTEND_DIST_DIR", tmp_path)

    response = TestClient(api_module.app).get("/observatory")

    assert response.status_code == 200
    assert response.text == "<main>Hosted app</main>"


def test_login_path_serves_frontend_application(monkeypatch, tmp_path) -> None:
    (tmp_path / "index.html").write_text("<div id=\"root\"></div>", encoding="utf-8")
    monkeypatch.setattr(api_module, "FRONTEND_DIST_DIR", tmp_path)

    response = TestClient(api_module.app).get("/login")

    assert response.status_code == 200
    assert response.text == "<div id=\"root\"></div>"


def test_frontend_route_serves_existing_asset(monkeypatch, tmp_path) -> None:
    asset = tmp_path / "assets"
    asset.mkdir()
    (asset / "app.js").write_text("console.log('hosted')", encoding="utf-8")
    (tmp_path / "index.html").write_text("<main>Hosted app</main>", encoding="utf-8")
    monkeypatch.setattr(api_module, "FRONTEND_DIST_DIR", tmp_path)

    response = TestClient(api_module.app).get("/assets/app.js")

    assert response.status_code == 200
    assert response.text == "console.log('hosted')"


def test_frontend_fallback_does_not_capture_api_paths(monkeypatch, tmp_path) -> None:
    (tmp_path / "index.html").write_text("<main>Hosted app</main>", encoding="utf-8")
    monkeypatch.setattr(api_module, "FRONTEND_DIST_DIR", tmp_path)
    monkeypatch.delenv("AUTH_EMAIL", raising=False)
    monkeypatch.delenv("AUTH_PASSWORD_HASH", raising=False)
    monkeypatch.delenv("AUTH_SECRET_KEY", raising=False)

    response = TestClient(api_module.app).get("/api/not-a-route")

    assert response.status_code == 503
    assert "not configured" in response.json()["detail"].lower()
