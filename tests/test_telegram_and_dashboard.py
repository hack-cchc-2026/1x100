"""Pruebas de renderizado ejecutivo, envío real Telegram (mock transport) y Dashboard de Obra."""

from __future__ import annotations

import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from aguila.backend import access
from aguila.backend.app import DEFAULT_SITE_ID, AppSettings, create_app
from aguila.backend.notifier import TelegramHttpChannel

REPO_ROOT = Path(__file__).resolve().parents[1]


def _sharp_jpeg() -> bytes:
    img = Image.new("RGB", (320, 240), (150, 150, 150))
    draw = ImageDraw.Draw(img)
    for x in range(0, 320, 20):
        for y in range(0, 240, 20):
            draw.rectangle(
                [x, y, x + 20, y + 20],
                fill=(25, 25, 25) if ((x + y) // 20) % 2 == 0 else (235, 235, 235),
            )
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def test_telegram_report_dispatch_idempotency_and_html_export(tmp_path: Path) -> None:
    calls: list[tuple[str, bytes]] = []
    fail_document = False

    def handler(request: httpx.Request) -> httpx.Response:
        method = request.url.path.rsplit("/", 1)[-1]
        calls.append((method, request.content))
        if fail_document and method == "sendDocument":
            return httpx.Response(400, json={"ok": False, "description": "Rejected"})
        return httpx.Response(200, json={"ok": True, "result": {"message_id": len(calls)}})

    channel = TelegramHttpChannel(
        bot_token="123456:TEST_TOKEN_SECRET",
        chat_id="989334870",
        dry_run=False,
        offline_mode=False,
        public_url="https://aguila.example.com",
        http_transport=httpx.MockTransport(handler),
    )
    settings = AppSettings(
        development=True,
        db_path=tmp_path / "tg.db",
        evidence_dir=tmp_path / "evidence",
        protocols_path=REPO_ROOT / "config" / "inspection_protocols.yaml",
        contracts_path=REPO_ROOT / "config" / "subcontractor_contracts.yaml",
        seed_fixture_path=REPO_ROOT / "data" / "fixtures" / "seed_inspections.json",
        offline_mode=False,
        telegram_dry_run=False,
        seed_on_startup=False,
    )
    app = create_app(settings=settings, notification_channel=channel)
    sharp = _sharp_jpeg()

    with TestClient(app) as client:
        ses = client.post(
            "/api/v1/sessions",
            json={
                "session_id": "ses_tg_402",
                "unit_id": "DEPTO-402",
                "room_codes": ["BANO_PRINCIPAL"],
                "inspector_id": "Felipe Riquelme",
            },
        ).json()
        sello = next(c for c in ses["controls"] if c["step_code"] == "SELLO_SILICONA_TINA")
        r_eval = client.post(
            f"/api/v1/sessions/ses_tg_402/controls/{sello['instance_id']}/evaluate",
            data={
                "op_id": "op_tg_eval_1",
                "outcome": "OBSERVED",
                "inspector_text": "Sello de silicona cortado junto a tina.",
            },
            files={"photo": ("sello.jpg", sharp, "image/jpeg")},
        )
        assert r_eval.status_code == 201
        assert any(m == "sendMessage" for m, _ in calls)
        calls.clear()

        # Emite informe -> envía tarjeta PNG + ficha HTML + documento + foto evidencia.
        rep = client.post(
            "/api/v1/sessions/ses_tg_402/reports",
            json={"op_id": "op_tg_rep_1", "actor_id": "Felipe Riquelme"},
        )
        assert rep.status_code == 201
        body = rep.json()
        assert body["delivery_status"] == "ALERT_SENT"
        methods = [m for m, _ in calls]
        assert methods[:3] == ["sendPhoto", "sendMessage", "sendDocument"]
        assert methods[-1] == "sendPhoto"
        msg_payload = calls[1][1].decode("utf-8", errors="ignore")
        assert "Felipe Riquelme" in msg_payload
        assert "DEPTO-402" in msg_payload
        assert "Abrir Dashboard en" in msg_payload
        assert "Conclusión" in json.loads(msg_payload)["text"]
        assert all(b"Aguila_propuesta.html" not in raw for _, raw in calls)

        # Replay idempotente con mismo op_id NO vuelve a disparar Telegram.
        calls_before = len(calls)
        replay = client.post(
            "/api/v1/sessions/ses_tg_402/reports",
            json={"op_id": "op_tg_rep_1", "actor_id": "Felipe Riquelme"},
        )
        assert replay.status_code == 200
        assert len(calls) == calls_before

        # Reenvío manual vía endpoint dedicado.
        resend = client.post(f"/api/v1/reports/{body['report_id']}/send-telegram")
        assert resend.status_code == 200
        assert resend.json()["outcome"] == "PROVIDER_ACCEPTED"
        assert "html_report" in resend.json()["sent_parts"]

        # Export HTML ejecutivo autocontenido con foto base64 y trazabilidad del inspector.
        exported = client.get(f"/api/v1/reports/{body['report_id']}/export")
        assert exported.status_code == 200
        assert "text/html" in exported.headers["content-type"]
        assert "Felipe Riquelme" in exported.text
        assert "data:image/jpeg;base64," in exported.text
        assert "Sello de silicona cortado junto a tina." in exported.text

        oid = body["findings"][0]["observation_id"]
        route = f"/api/v1/reports/{body['report_id']}/proposals/{oid}/send-telegram"
        fail_document = True
        resend = client.post(f"/api/v1/reports/{body['report_id']}/send-telegram")
        assert resend.json()["delivery_status"] == "DELIVERY_FAILED"
        assert client.post(route).status_code == 409
        fail_document = False
        assert client.post(f"/api/v1/reports/{body['report_id']}/send-telegram").json()["delivery_status"] == "ALERT_SENT"
        original = channel.chat_id
        channel.chat_id = "another"
        assert client.post(route).status_code == 409
        channel.chat_id = original
        before = len(calls)
        assert client.post(route.replace(f"/{oid}/", "/otro/")).status_code == 409
        assert client.post(route).json()["outcome"] == "PROVIDER_ACCEPTED"
        assert len(calls) == before + 1
        assert calls[-1][0] == "sendDocument"
        assert b"Aguila_propuesta.html" in calls[-1][1]
        assert b"CLP" in calls[-1][1]
        assert client.post(route).json()["duplicate"]
        assert len(calls) == before + 1
        assert app.state.storage.get_observation(oid).remediation_decision is None


def test_telegram_channel_redacts_token_and_respects_dry_run() -> None:
    def fail_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError(f"failed calling {request.url}")

    secret = "999999:SUPER_SECRET_BOT_TOKEN"
    dry_ch = TelegramHttpChannel(
        bot_token=secret,
        chat_id="12345",
        dry_run=True,
        offline_mode=False,
        http_transport=httpx.MockTransport(fail_handler),
    )
    assert dry_ch.is_enabled() is False

    live_ch = TelegramHttpChannel(
        bot_token=secret,
        chat_id="12345",
        dry_run=False,
        offline_mode=False,
        http_transport=httpx.MockTransport(fail_handler),
    )
    from aguila.domain.models import ObservationRecord

    obs = ObservationRecord(
        observation_id="obs_redact_1",
        unit_id="DEPTO-101",
        room_code="BANO_PRINCIPAL",
        step_code="SELLO_SILICONA_TINA",
        specialty="GASFITERIA_SELLOS",
        severity="CRITICAL",
        status="OPEN",
        summary="Sello abierto",
        recommended_action="Reaplicar",
        created_at=datetime.now(timezone.utc).isoformat(),
    )
    res = live_ch.send_observation(obs)
    assert res.outcome == "FAILED"
    assert res.error is not None
    assert secret not in res.error
    assert "[REDACTED]" in res.error


def test_manager_dashboard_kpis_seed_filter_and_rbac(tmp_path: Path, monkeypatch) -> None:
    settings = AppSettings(
        development=True,
        db_path=tmp_path / "dash.db",
        evidence_dir=tmp_path / "evidence",
        protocols_path=REPO_ROOT / "config" / "inspection_protocols.yaml",
        contracts_path=REPO_ROOT / "config" / "subcontractor_contracts.yaml",
        seed_fixture_path=REPO_ROOT / "data" / "fixtures" / "seed_inspections.json",
        offline_mode=True,
        seed_on_startup=True,
    )
    app = create_app(settings=settings)
    sharp = _sharp_jpeg()

    with TestClient(app) as client:
        # Sin visitas de terreno y include_seed=false -> 0 unidades reales.
        empty_dash = client.get("/api/v1/manager/dashboard").json()
        assert empty_dash["kpis"]["total_units"] == 0
        assert empty_dash["include_seed"] is False

        # Con include_seed=true -> incluye unidades sintéticas de referencia.
        seed_dash = client.get("/api/v1/manager/dashboard?include_seed=true").json()
        assert seed_dash["kpis"]["total_units"] > 0

        # Crear visita real con hallazgo vencido (>24h en gasfitería) y foto de cierre.
        ses = client.post(
            "/api/v1/sessions",
            json={
                "session_id": "ses_dash_405",
                "unit_id": "DEPTO-405",
                "room_codes": ["BANO_PRINCIPAL"],
                "inspector_id": "Rodrigo Inspector",
            },
        ).json()
        sello = next(c for c in ses["controls"] if c["step_code"] == "SELLO_SILICONA_TINA")
        old_ts = (datetime.now(timezone.utc) - timedelta(hours=30)).isoformat()
        r_obs = client.post(
            f"/api/v1/sessions/ses_dash_405/controls/{sello['instance_id']}/evaluate",
            data={
                "op_id": "op_dash_1",
                "outcome": "OBSERVED",
                "inspector_text": "Filtración bajo tina.",
                "captured_at_local": old_ts,
            },
            files={"photo": ("before.jpg", sharp, "image/jpeg")},
        )
        assert r_obs.status_code == 201
        obs_id = r_obs.json()["observation"]["observation_id"]

        # Adjuntar foto de reparación -> awaiting_human_validation == 1.
        c_res = client.post(
            f"/api/v1/observations/{obs_id}/close",
            data={"closure_note": "Sello rehecho."},
            files={"photo": ("after.jpg", sharp, "image/jpeg")},
        )
        assert c_res.status_code == 200

        dash = client.get("/api/v1/manager/dashboard").json()
        assert dash["kpis"]["total_units"] == 1
        assert dash["kpis"]["blocked_units"] == 1
        assert dash["kpis"]["overdue_sla"] == 1
        assert dash["kpis"]["awaiting_human_validation"] == 1
        assert dash["unit_cards"][0]["unit_id"] == "DEPTO-405"
        assert dash["priority_actions"][0]["sla_state"] == "OVERDUE"

    # RBAC producción: INSPECTOR no puede leer /manager/dashboard ni enviar/exportar.
    metadata = {"aguila_role": "INSPECTOR", "site_id": DEFAULT_SITE_ID}

    async def fake_provider(path, token):
        assert path == "user" and token == "tok"
        return {"id": "insp-1", "app_metadata": metadata}

    monkeypatch.setattr(access, "provider", fake_provider)
    prod_app = create_app(
        AppSettings(
            development=False,
            db_path=tmp_path / "prod.db",
            evidence_dir=tmp_path / "prod_ev",
            protocols_path=REPO_ROOT / "config" / "inspection_protocols.yaml",
            contracts_path=REPO_ROOT / "config" / "subcontractor_contracts.yaml",
            seed_on_startup=False,
            offline_mode=True,
        )
    )
    with TestClient(prod_app, base_url="https://testserver") as prod_client:
        prod_client.cookies.set(access.COOKIE, "tok")
        assert prod_client.get("/api/v1/manager/dashboard").status_code == 403
        assert prod_client.post("/api/v1/reports/r/proposals/o/send-telegram").status_code == 403
        metadata["aguila_role"] = "SITE_MANAGER"
        assert prod_client.get("/api/v1/manager/dashboard").status_code == 200


def test_los_boldos_document_and_priorities():
    from types import SimpleNamespace
    from aguila.backend.telegram_brief import proposal_document, summary

    sample = REPO_ROOT / "docs/entrega/Demo/Los_Boldos_propuesta.json"
    proposal = json.loads(sample.read_text(encoding="utf-8"))["proposal"]
    finding = dict(observation_id=proposal["observation_id"], room_code="Baño",
                   inspector_text="<prueba>", severity="CRITICAL", evidence_pending=True)
    report = SimpleNamespace(unit_id="402", version_no=1, report_id="v1", inspector_id="Equipo",
                             report_state="PARTIAL", metrics=SimpleNamespace(pending_p=2, applicable_a=5),
                             findings=[dict(severity="HIGH", inspector_text="Otro")] * 4 + [finding])
    brief = summary(report, True)
    assert brief.index("&lt;prueba&gt;") < brief.index("Otro")
    assert "falta evidencia" in brief and "Completar la inspección" in brief
    caption, raw = proposal_document(report, finding, proposal)
    assert "171.741" in caption and "Simulación" in caption
    detail = raw.decode()
    assert "&lt;prueba&gt;" in detail and "Excede plazo" in detail
    assert all(o["titulo"] in detail for o in proposal["opciones"])
