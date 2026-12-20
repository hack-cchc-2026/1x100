"""Atajos de demo: apagados por defecto, y con la bandera solo dan acceso ficticio."""
from fastapi.testclient import TestClient

from aguila.backend import access
from aguila.backend.app import AppSettings, DEFAULT_SITE_ID, create_app

DEMO_ROUTES = ["/api/v1/auth/demo-login", "/api/v1/auth/guest"]


def client_for(tmp_path, demo_login=False, development=False):
    settings = AppSettings(db_path=tmp_path/"unit.db", evidence_dir=tmp_path/"photos",
                           seed_on_startup=False, development=development, offline_mode=False,
                           demo_login=demo_login)
    return TestClient(create_app(settings), base_url="https://testserver")


def test_flag_off_by_default(monkeypatch):
    monkeypatch.delenv("AGUILA_DEMO_LOGIN", raising=False)
    assert AppSettings.from_env().demo_login is False
    monkeypatch.setenv("AGUILA_DEMO_LOGIN", "true")
    assert AppSettings.from_env().demo_login is True


def test_without_flag_login_is_unchanged(tmp_path, monkeypatch):
    monkeypatch.setenv("AGUILA_DEMO_INSPECTOR_PASSWORD", "no-se-usa")
    with client_for(tmp_path) as client:
        assert client.get("/api/v1/auth/demo").status_code == 404
        for path in DEMO_ROUTES:
            assert client.post(path, json={"account": "inspector"}).status_code in {404, 405}
        # Una cookie de invitado (aunque estuviera bien firmada) no abre nada sin la bandera.
        client.cookies.set(access.DEMO_COOKIE, access.GuestTokens().issue())
        assert client.get("/api/v1/auth/me").status_code == 401
        assert client.get("/api/v1/manager/inbox").status_code == 401


def test_flag_ignored_in_development(tmp_path):
    with client_for(tmp_path, demo_login=True, development=True) as client:
        assert client.get("/api/v1/auth/demo").status_code == 404
        assert client.get("/api/v1/auth/me").json()["development"] is True


def test_guest_is_limited_inspector(tmp_path):
    with client_for(tmp_path, demo_login=True) as client:
        options = client.get("/api/v1/auth/demo").json()
        assert options["guest"] is True and options["site_id"] == DEFAULT_SITE_ID
        res = client.post("/api/v1/auth/guest")
        assert res.status_code == 200
        cookie = next(c for c in res.headers.get_list("set-cookie")
                      if c.startswith(access.DEMO_COOKIE))
        assert access.DEMO_COOKIE in cookie and "HttpOnly" in cookie and "Secure" in cookie
        assert "Max-Age" not in cookie and "expires" not in cookie.lower()  # cookie de sesión
        me = client.get("/api/v1/auth/me").json()
        assert me["role"] == "INSPECTOR" and me["demo"] is True
        assert me["site_id"] == DEFAULT_SITE_ID and me["actor_id"].startswith("demo-invitado-")
        assert client.get("/api/v1/manager/inbox").status_code == 403
        assert client.post("/api/v1/sessions",
                           json={"site_id": "OTRA", "unit_id": "101"}).status_code == 403
        snap = client.post("/api/v1/sessions", json={"unit_id": "101", "inspector_id": "otro"})
        assert snap.json()["session"]["inspector_id"] == me["actor_id"]
        client.post("/api/v1/auth/logout")
        assert client.get("/api/v1/auth/me").status_code == 401


def test_forged_or_expired_guest_rejected(tmp_path, monkeypatch):
    tokens = access.GuestTokens("clave")
    assert tokens.read(access.GuestTokens("otra").issue()) is None
    assert tokens.read("basura") is None
    good = tokens.issue()
    assert tokens.read(good).startswith("demo-invitado-")
    monkeypatch.setattr(access.time, "time", lambda: 10**10)
    assert tokens.read(good) is None


def test_demo_account_password_stays_on_server(tmp_path, monkeypatch):
    calls = []

    async def fake_provider(path, token="", body=None):
        if body:
            calls.append(body)
            return {"access_token": "demo-token", "expires_in": 3600}
        return {"id": "u1", "email": "inspector.demo@aguila-demo.test",
                "app_metadata": {"aguila_role": "INSPECTOR", "site_id": DEFAULT_SITE_ID}}

    monkeypatch.setattr(access, "provider", fake_provider)
    monkeypatch.setenv("AGUILA_DEMO_INSPECTOR_PASSWORD", "secreto-servidor")
    monkeypatch.delenv("AGUILA_DEMO_ENCARGADO_PASSWORD", raising=False)
    with client_for(tmp_path, demo_login=True) as client:
        options = client.get("/api/v1/auth/demo")
        assert "secreto-servidor" not in options.text
        assert [a["account"] for a in options.json()["accounts"]] == ["inspector"]
        assert client.post("/api/v1/auth/demo-login",
                           json={"account": "encargado"}).status_code == 404
        res = client.post("/api/v1/auth/demo-login", json={"account": "inspector"})
        assert res.status_code == 200 and "secreto-servidor" not in res.text
        assert calls == [{"email": "inspector.demo@aguila-demo.test",
                          "password": "secreto-servidor"}]
        me = client.get("/api/v1/auth/me").json()
        assert me["role"] == "INSPECTOR" and me["demo"] is True


def test_demo_account_only_with_fictitious_domain(monkeypatch):
    monkeypatch.setenv("AGUILA_DEMO_INSPECTOR_PASSWORD", "x")
    monkeypatch.setenv("AGUILA_DEMO_INSPECTOR_EMAIL", "alguien@empresa.cl")
    assert "inspector" not in access.demo_accounts()


def test_demo_data_version_is_explicit_and_not_cached(tmp_path, monkeypatch):
    monkeypatch.setenv("AGUILA_DEMO_DATA_VERSION", "boldos-02")
    with client_for(tmp_path, development=True) as client:
        result = client.get("/api/v1/auth/me")
        assert result.headers["cache-control"] == "no-store"
        assert result.json()["demo_data_version"] == "boldos-02"
        for invalid in ("", "a:b", "x" * 65):
            monkeypatch.setenv("AGUILA_DEMO_DATA_VERSION", invalid)
            assert "demo_data_version" not in client.get("/api/v1/auth/me").json()
