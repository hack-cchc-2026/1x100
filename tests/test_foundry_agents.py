"""Contracts and integration of the four versioned Azure Foundry agents."""

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from aguila.backend.agent import ConversationalAgentService, RemoteLlmReply
from aguila.backend.app import AppSettings, create_app
from aguila.backend.foundry import AGENT_NAMES, FoundryClient
from aguila.domain.normativa_catalog import NormativeCatalog


ENDPOINT = "https://example.services.ai.azure.com/api/projects/test"


class FakeFoundry:
    configured = True
    stt_configured = False

    def __init__(self):
        self.calls = []

    def agent_label(self, role):
        return f"{AGENT_NAMES[role]} v3 · Azure Foundry"

    async def complete(self, role, payload, timeout, max_output_tokens=1000):
        self.calls.append((role, payload))
        if role == "report":
            data = json.loads(payload["messages"][-1]["content"])
            return json.dumps({
                "ordered_observation_ids": [item["id"] for item in reversed(data["hallazgos"])],
                "ordered_pending_ids": [item["id"] for item in reversed(data["pendientes"])],
            })
        if role == "conversation":
            return json.dumps({
                "speech_reply": "Abre el tablero energizado.", "action": "MARK_CONFORMANT", "note": "",
            })
        raise AssertionError(f"Unexpected role {role}")


def test_published_definitions_match_adapter():
    definitions = json.loads(Path("config/foundry_agents.json").read_text(encoding="utf-8"))
    assert set(definitions) == set(AGENT_NAMES.values())
    for agent in definitions.values():
        definition = agent["definition"]
        assert definition["tools"] == [] and definition["tool_choice"] == "none"
        assert definition["model"] == "gpt-5-mini"
        assert definition["instructions"]
        assert definition["text"]["format"]["schema"]["required"] == ["result"]
        assert definition["text"]["format"]["strict"] is True


def test_responses_contract_and_tool_rejection(monkeypatch):
    monkeypatch.setenv("AZURE_TENANT_ID", "test-tenant")
    monkeypatch.setenv("AZURE_CLIENT_ID", "test-client")
    monkeypatch.setenv("AZURE_CLIENT_SECRET", "synthetic-test-secret")
    client = FoundryClient(ENDPOINT, auth_mode="service_principal")
    seen = []
    original = httpx.AsyncClient

    async def token(resource):
        assert resource == "https://ai.azure.com"
        return "synthetic-token"

    monkeypatch.setattr(client, "_token", token)

    def handle(request):
        body = json.loads(request.content)
        seen.append(body)
        assert request.url.path.endswith("/openai/v1/responses")
        assert request.headers["authorization"] == "Bearer synthetic-token"
        assert body["agent_reference"] == {"type": "agent_reference", "name": "Visual", "version": "3"}
        assert body["store"] is False
        assert "text" not in body and "tool_choice" not in body
        assert all(item["type"] == "message" for item in body["input"])
        assert body["input"][-1]["content"][1]["image_url"] == "data:image/jpeg;base64,TEST"
        items = [{"type": "message", "content": [{"type": "output_text", "text": '{"result":{"speech_reply":"Vista externa.","action":"NONE","note":""}}'}]}]
        if len(seen) == 2:
            items.insert(0, {"type": "web_search_call"})
        return httpx.Response(200, json={"status": "completed", "output": items})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(handle)))
    payload = {
        "messages": [{"role": "system", "content": "Revisa el caso."},
                     {"role": "user", "content": "Datos sinteticos", "images": ["TEST"]}],
        "format": RemoteLlmReply.model_json_schema(),
    }
    result = asyncio.run(client.complete("visual", payload, 3))
    assert RemoteLlmReply.model_validate_json(result).action == "NONE"
    with pytest.raises(ValueError, match="no disponible"):
        asyncio.run(client.complete("visual", payload, 3))


def test_foundry_does_not_use_legacy_and_preserves_safety(monkeypatch):
    monkeypatch.setenv("AGUILA_INFERENCE_URL", "http://legacy-host")
    fake = FakeFoundry()
    catalog = NormativeCatalog.from_migrations_dir(Path("supabase/migrations"))
    monkeypatch.delenv("AGUILA_INFERENCE_PROVIDER", raising=False)
    assert not ConversationalAgentService(catalog).remote_configured
    service = ConversationalAgentService(catalog, foundry=fake)
    assert service.inference_url == ""
    assert service.status()["provider"] == "foundry"
    assert service.status()["stt_configured"] is False
    result = asyncio.run(service.handle_turn(transcript_text="Repite el paso", state_summary={}))
    assert fake.calls and fake.calls[0][0] == "conversation"
    assert result.action == "NONE"
    assert "Abre el tablero" not in result.speech_reply
    before = len(fake.calls)
    asyncio.run(service.handle_turn(transcript_text="Abre el tablero energizado"))
    assert len(fake.calls) == before


def test_foundry_report_frozen_order_and_idempotency(tmp_path, monkeypatch):
    fake = FakeFoundry()
    monkeypatch.setattr(FoundryClient, "from_env", classmethod(lambda cls: fake))
    monkeypatch.setenv("AGUILA_INFERENCE_PROVIDER", "foundry")
    monkeypatch.setenv("VLM_DRY_RUN", "true")
    app = create_app(AppSettings(
        development=True, offline_mode=True, seed_on_startup=False,
        db_path=tmp_path / "test.db", evidence_dir=tmp_path / "evidence",
    ))
    client = TestClient(app)
    created = client.post("/api/v1/sessions", json={
        "session_id": "ses_foundry", "unit_id": "UNIT-A", "room_codes": ["BANO_PRINCIPAL"],
    })
    assert created.status_code == 201
    controls = created.json()["controls"]
    base = "/api/v1/sessions/ses_foundry"
    first = client.post(f"{base}/controls/{controls[0]['instance_id']}/evaluate",
                        data={"op_id": "first", "outcome": "OBSERVED", "inspector_text": "Defecto inicial."})
    assert first.status_code == 201
    emitted = client.post(base + "/reports", json={"op_id": "report-first"})
    assert emitted.status_code == 201
    report = emitted.json()
    assert report["organization"]["engine"] == "AZURE_FOUNDRY"
    assert "render_snapshot" not in report
    stored = app.state.storage.get_report(report["report_id"])
    assert stored.render_snapshot and len(stored.render_snapshot.observations) == 1
    assert stored.render_snapshot.observations[0].remediation_decision is None
    assert report["metrics"] == first.json()["metrics"]
    assert len(report["findings"]) == 1
    assert client.post(base + "/reports", json={"op_id": "report-first"}).json() == report
    assert len([item for item in fake.calls if item[0] == "report"]) == 1
    export = f"/api/v1/reports/{report['report_id']}/export"
    original = client.get(export).text
    assert "Defecto inicial." in original
    second = client.post(f"{base}/controls/{controls[1]['instance_id']}/evaluate",
                         data={"op_id": "second", "outcome": "OBSERVED", "inspector_text": "Hallazgo nuevo."})
    assert second.status_code == 201
    assert client.get(export).text == original


def test_report_rejects_fabricated_ids(tmp_path, monkeypatch):
    fake = FakeFoundry()

    async def invalid(role, payload, timeout, max_output_tokens=1000):
        return '{"ordered_observation_ids":["inventado"],"ordered_pending_ids":[]}'

    fake.complete = invalid
    monkeypatch.setattr(FoundryClient, "from_env", classmethod(lambda cls: fake))
    monkeypatch.setenv("VLM_DRY_RUN", "true")
    client = TestClient(create_app(AppSettings(
        development=True, offline_mode=True, seed_on_startup=False,
        db_path=tmp_path / "invalid.db", evidence_dir=tmp_path / "evidence",
    )))
    client.post("/api/v1/sessions", json={
        "session_id": "ses_invalid", "unit_id": "U", "room_codes": ["BANO_PRINCIPAL"],
    })
    response = client.post("/api/v1/sessions/ses_invalid/reports", json={"op_id": "report-invalid"})
    assert response.status_code == 201
    body = response.json()
    assert body["organization"]["engine"] == "DETERMINISTIC_FALLBACK"
    assert "inventado" not in json.dumps(body)


def test_foundry_async_telegram_and_partial_delivery(tmp_path, monkeypatch):
    from aguila.backend.notifier import TelegramHttpChannel
    from aguila.backend.report_renderer import RenderedReportBundle

    fake = FakeFoundry()
    monkeypatch.setattr(FoundryClient, "from_env", classmethod(lambda cls: fake))
    monkeypatch.setenv("VLM_DRY_RUN", "true")
    calls = []

    def handle(request):
        method = request.url.path.rsplit("/", 1)[-1]
        calls.append(method)
        return httpx.Response(200, json={"ok": True, "result": {"message_id": len(calls)}})

    channel = TelegramHttpChannel(
        bot_token="TEST_TOKEN", chat_id="123", dry_run=False, offline_mode=False,
        http_transport=httpx.MockTransport(handle),
    )
    app = create_app(AppSettings(
        development=True, offline_mode=False, telegram_dry_run=False, seed_on_startup=False,
        db_path=tmp_path / "async.db", evidence_dir=tmp_path / "evidence",
    ), notification_channel=channel)
    client = TestClient(app)
    assert client.post("/api/v1/sessions", json={
        "session_id": "ses_async", "unit_id": "U", "room_codes": ["BANO_PRINCIPAL"],
    }).status_code == 201
    emitted = client.post("/api/v1/sessions/ses_async/reports", json={"op_id": "report"})
    assert emitted.status_code == 201
    assert emitted.json()["delivery_status"] == "PENDING_DISPATCH"
    report_id = emitted.json()["report_id"]
    assert app.state.storage.get_report(report_id).delivery_status == "ALERT_SENT"
    assert calls[:3] == ["sendPhoto", "sendMessage", "sendDocument"]
    count = len(calls)
    assert client.post("/api/v1/sessions/ses_async/reports", json={"op_id": "report"}).status_code == 200
    assert len(calls) == count

    def partial(request):
        if request.url.path.endswith("/sendDocument"):
            return httpx.Response(500, json={"ok": False, "description": "Test failure"})
        return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})

    failing = TelegramHttpChannel(
        bot_token="TEST_TOKEN", chat_id="123", dry_run=False, offline_mode=False,
        http_transport=httpx.MockTransport(partial),
    )
    result = failing.send_report(RenderedReportBundle(
        report_id=report_id, card_png=b"png", short_caption_html="Test",
        summary_html="Test", html_filename="test.html", html_bytes=b"html", photo_attachments=[],
    ))
    assert result.outcome == "FAILED"
    assert result.sent_parts == ("card_png", "summary_text")
