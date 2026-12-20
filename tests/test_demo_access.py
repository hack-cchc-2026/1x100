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
        assert options["guest"] is True and options["site_id"] == access.DEMO_SITE_ID
        res = client.post("/api/v1/auth/guest")
        assert res.status_code == 200
        cookie = next(c for c in res.headers.get_list("set-cookie")
                      if c.startswith(access.DEMO_COOKIE))
        assert access.DEMO_COOKIE in cookie and "HttpOnly" in cookie and "Secure" in cookie
        assert "Max-Age" not in cookie and "expires" not in cookie.lower()  # cookie de sesión
        me = client.get("/api/v1/auth/me").json()
        assert me["role"] == "INSPECTOR" and me["demo"] is True
        assert me["site_id"] == access.DEMO_SITE_ID and me["actor_id"].startswith("demo-invitado-")
        assert client.get("/api/v1/manager/inbox").status_code == 403
        assert client.post("/api/v1/sessions",
                           json={"site_id": "OTRA", "unit_id": "101"}).status_code == 403
        snap = client.post("/api/v1/sessions", json={"unit_id": "101", "inspector_id": "otro"})
        assert snap.json()["session"]["inspector_id"] == me["actor_id"]
        assert snap.json()["session"]["site_id"] == access.DEMO_SITE_ID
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
        assert me["site_id"] == access.DEMO_SITE_ID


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


def test_enabled_flag_alias(monkeypatch):
    monkeypatch.delenv("AGUILA_DEMO_LOGIN", raising=False)
    monkeypatch.setenv("AGUILA_DEMO_LOGIN_ENABLED", "true")
    assert AppSettings.from_env().demo_login is True
    monkeypatch.setenv("AGUILA_DEMO_LOGIN", "false")
    assert AppSettings.from_env().demo_login is False


def test_demo_session_never_dispatches_real_telegram(tmp_path, monkeypatch):
    import httpx
    from aguila.backend.notifier import TelegramHttpChannel

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})

    channel = TelegramHttpChannel(
        bot_token="123456:TEST_TOKEN",
        chat_id="989334870",
        dry_run=False,
        offline_mode=False,
        http_transport=httpx.MockTransport(handler),
    )

    async def fake_provider(path, token="", body=None):
        if body:
            return {"access_token": "enc-tok", "expires_in": 3600}
        return {
            "id": "demo-mgr-1",
            "email": "encargado.demo@aguila-demo.test",
            "app_metadata": {"aguila_role": "SITE_MANAGER", "site_id": DEFAULT_SITE_ID},
        }

    monkeypatch.setattr(access, "provider", fake_provider)
    monkeypatch.setenv("AGUILA_DEMO_ENCARGADO_PASSWORD", "secreto-demo")
    settings = AppSettings(
        db_path=tmp_path / "demo_tg.db",
        evidence_dir=tmp_path / "photos",
        seed_on_startup=False,
        development=False,
        offline_mode=False,
        telegram_dry_run=False,
        demo_login=True,
    )
    app = create_app(settings, notification_channel=channel)
    with TestClient(app, base_url="https://testserver") as client:
        assert client.post("/api/v1/auth/guest").status_code == 200
        snap = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_demo_tg", "unit_id": "DEPTO-302", "room_codes": ["BANO_PRINCIPAL"]},
        ).json()
        ctrl = snap["controls"][1]
        ev = client.post(
            f"/api/v1/sessions/ses_demo_tg/controls/{ctrl['instance_id']}/evaluate",
            data={"op_id": "op_demo_1", "outcome": "OBSERVED", "inspector_text": "Prueba demo aislada."},
        )
        assert ev.status_code == 201
        obs_id = ev.json()["observation"]["observation_id"]
        demo_observation = app.state.demo_app.state.storage.get_observation(obs_id)
        assert demo_observation.site_id == access.DEMO_SITE_ID
        assert channel.send_observation(demo_observation).outcome == "OFFLINE_LOCAL"
        rep = client.post("/api/v1/sessions/ses_demo_tg/reports", json={"op_id": "rep_demo_1"})
        assert rep.status_code == 201
        assert rep.json()["delivery_status"] == "LOCAL_ONLY"

        assert client.post("/api/v1/auth/demo-login", json={"account": "encargado"}).status_code == 200
        resend = client.post(f"/api/v1/reports/{rep.json()['report_id']}/send-telegram")
        assert resend.status_code == 200
        assert resend.json()["outcome"] == "OFFLINE_LOCAL"
        assert resend.json()["delivery_status"] == "LOCAL_ONLY"
        prop = client.post(f"/api/v1/reports/{rep.json()['report_id']}/proposals/{obs_id}/send-telegram")
        assert prop.status_code == 409
    assert calls == []


def test_demo_sandbox_separates_visits_observations_and_evidence(tmp_path, monkeypatch):
    import io
    from PIL import Image, ImageDraw

    async def fake_provider(path, token="", body=None):
        if body:
            return {"access_token": "real-token", "expires_in": 3600}
        assert token == "real-token"
        return {"id": "real-inspector", "email": "inspector@empresa.cl",
                "app_metadata": {"aguila_role": "INSPECTOR", "site_id": DEFAULT_SITE_ID}}

    monkeypatch.setattr(access, "provider", fake_provider)
    monkeypatch.setenv("VLM_DRY_RUN", "true")
    image = Image.new("RGB", (320, 240), (140, 140, 140))
    draw = ImageDraw.Draw(image)
    for x in range(0, 320, 20):
        draw.rectangle([x, 0, x + 10, 240], fill=(25, 25, 25))
    buf = io.BytesIO()
    image.save(buf, format="JPEG")
    photo = buf.getvalue()

    with client_for(tmp_path, demo_login=True) as client:
        app = client.app
        sandbox = app.state.demo_app
        assert sandbox.state.settings.site_id == access.DEMO_SITE_ID
        assert sandbox.state.settings.telegram_dry_run is True
        assert sandbox.state.settings.db_engine == "sqlite"
        assert sandbox.state.storage.db_path != app.state.storage.db_path
        assert sandbox.state.vault.evidence_dir != app.state.vault.evidence_dir

        credentials = {"email": "inspector@empresa.cl", "password": "test"}
        assert client.post("/api/v1/auth/login", json=credentials).status_code == 200
        assert client.post("/api/v1/sessions", json={"session_id": "ses_real_private", "unit_id": "101"}).status_code == 201
        fields = {"observation_id": "obs_real_private", "unit_id": "101", "room_code": "BANO_PRINCIPAL",
                  "step_code": "SELLO_SILICONA_TINA", "inspector_note": "Dato real privado"}
        before = client.post("/api/v1/observations", data=fields, files={"photo": ("before.jpg", photo, "image/jpeg")})
        assert before.status_code == 201
        evidence_url = before.json()["observation"]["evidence_before_url"]
        assert client.get(evidence_url).status_code == 200

        assert client.post("/api/v1/auth/guest").status_code == 200
        assert client.get("/api/v1/auth/me").json()["site_id"] == access.DEMO_SITE_ID
        assert client.get("/api/v1/sessions").json()["count"] == 0
        assert client.get("/api/v1/sessions/ses_real_private").status_code == 404
        assert client.post("/api/v1/sessions/ses_real_private/pause").status_code == 404
        assert client.get("/api/v1/observations").json()["count"] == 0
        assert client.get(evidence_url).status_code == 404
        assert client.post("/api/v1/sessions", json={"site_id": DEFAULT_SITE_ID, "unit_id": "101"}).status_code == 403
        assert client.post("/api/v1/sessions", json={"session_id": "ses_demo_private", "unit_id": "101"}).status_code == 201
        assert client.post("/api/v1/observations", data={**fields, "inspector_note": "Dato sintético"}).status_code == 201
        assert client.get("/api/v1/observations").json()["observations"][0]["site_id"] == access.DEMO_SITE_ID
        assert client.post("/api/v1/auth/logout").status_code == 200
        assert client.post("/api/v1/auth/login", json=credentials).status_code == 200
        assert client.get("/api/v1/sessions/ses_demo_private").status_code == 404
        assert client.get("/api/v1/sessions/ses_real_private").json()["session"]["status"] == "IN_PROGRESS"
        assert client.get("/api/v1/observations").json()["observations"][0]["inspector_note"] == "Dato real privado"
        assert client.get(evidence_url).status_code == 200


def test_admin_role_can_test_both_flows_while_roles_stay_restricted(tmp_path, monkeypatch):
    import io
    from PIL import Image, ImageDraw

    role_holder = {"role": "INSPECTOR"}

    async def fake_provider(path, token="", body=None):
        return {
            "id": f"user-{role_holder['role'].lower()}",
            "email": "usuario@empresa.cl",
            "app_metadata": {"aguila_role": role_holder["role"], "site_id": DEFAULT_SITE_ID},
        }

    monkeypatch.setattr(access, "provider", fake_provider)
    img = Image.new("RGB", (320, 240), (140, 140, 140))
    draw = ImageDraw.Draw(img)
    for x in range(0, 320, 20):
        draw.rectangle([x, 0, x + 10, 240], fill=(25, 25, 25))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    sharp = buf.getvalue()

    with client_for(tmp_path, demo_login=False) as client:
        client.cookies.set(access.COOKIE, "tok-real")

        # 1. INSPECTOR: bloqueado en gestión, /auth/me no permite cambio de rol.
        me_ins = client.get("/api/v1/auth/me").json()
        assert me_ins["role"] == "INSPECTOR" and "can_switch_role" not in me_ins
        assert client.get("/api/v1/manager/dashboard").status_code == 403
        snap = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_rbac_roles", "unit_id": "DEPTO-101", "room_codes": ["BANO_PRINCIPAL"]},
        )
        assert snap.status_code == 201
        ctrl = next(c for c in snap.json()["controls"] if c["step_code"] == "SELLO_SILICONA_TINA")
        obs_id = client.post(
            f"/api/v1/sessions/ses_rbac_roles/controls/{ctrl['instance_id']}/evaluate",
            data={"op_id": "op_rbac_1", "outcome": "OBSERVED", "inspector_text": "Hallazgo real."},
            files={"photo": ("before.jpg", sharp, "image/jpeg")},
        ).json()["observation"]["observation_id"]
        assert client.post(
            f"/api/v1/observations/{obs_id}/review",
            json={"decision": "APPROVE_CLOSE", "actor_id": "x", "actor_role": "INSPECTOR", "rationale": "x"},
        ).status_code == 403

        # 2. SITE_MANAGER: accede a dashboard, bloqueado en rutas operativas de inspector.
        role_holder["role"] = "SITE_MANAGER"
        me_mgr = client.get("/api/v1/auth/me").json()
        assert me_mgr["role"] == "SITE_MANAGER" and "can_switch_role" not in me_mgr
        assert client.get("/api/v1/manager/dashboard").status_code == 200
        assert client.post("/api/v1/sessions", json={"unit_id": "DEPTO-102"}).status_code == 403

        # 3. ADMIN: can_switch_role=True, puede operar tanto Inspector como Encargado.
        role_holder["role"] = "ADMIN"
        me_adm = client.get("/api/v1/auth/me").json()
        assert me_adm["role"] == "ADMIN" and me_adm["can_switch_role"] is True
        assert client.post("/api/v1/sessions", json={"session_id": "ses_adm_1", "unit_id": "DEPTO-103"}).status_code == 201
        assert client.get("/api/v1/manager/dashboard").status_code == 200
        assert client.post(
            f"/api/v1/observations/{obs_id}/close",
            data={"closure_note": "Reparado."},
            files={"photo": ("after.jpg", sharp, "image/jpeg")},
        ).status_code == 200
        rev = client.post(
            f"/api/v1/observations/{obs_id}/review",
            json={"decision": "APPROVE_CLOSE", "actor_id": "admin", "actor_role": "ADMIN", "rationale": "Verificado."},
        )
        assert rev.status_code == 200
        assert rev.json()["observation"]["review_status"] == "CLOSED_BY_HUMAN"
