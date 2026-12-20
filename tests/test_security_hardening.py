import asyncio
import io
import json
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from aguila.backend import access
from aguila.backend.app import AppSettings, DEFAULT_SITE_ID, create_app
from aguila.backend.remediation_agent import _clean
from aguila.backend.visual_evidence import VisualEvidenceService
from aguila.backend.security import MAX_REQUEST_BYTES


def client_for(tmp_path, monkeypatch, development=False):
    monkeypatch.delenv("AGUILA_INFERENCE_URL", raising=False)
    monkeypatch.setenv("VLM_DRY_RUN", "true")
    settings = AppSettings(
        db_path=tmp_path / "security.db", evidence_dir=tmp_path / "evidence",
        seed_on_startup=False, development=development, offline_mode=True,
    )
    return TestClient(create_app(settings), base_url="https://testserver")


def session_and_control(client):
    response = client.post("/api/v1/sessions", json={
        "unit_id": "101", "session_id": "security_session", "room_codes": ["BANO_PRINCIPAL"],
    })
    assert response.status_code == 201
    snap = response.json()
    control = next(c for c in snap["controls"] if c["step_code"] == "CERAMICA_ADHERENCIA")
    return f"/api/v1/sessions/security_session/controls/{control['instance_id']}/evaluate"


def test_roles_and_budget_projection(tmp_path, monkeypatch):
    metadata = {"aguila_role": "INSPECTOR", "site_id": DEFAULT_SITE_ID}

    async def identify(path, token):
        assert path == "user" and token == "test"
        return {"id": "verified-user", "app_metadata": metadata}

    monkeypatch.setattr(access, "provider", identify)
    client = client_for(tmp_path, monkeypatch)
    client.cookies.set(access.COOKIE, "test")
    url = session_and_control(client)
    fields = {"op_id": "security_eval", "outcome": "OBSERVED", "inspector_text": "Palmeta suena hueca."}
    result = client.post(url, data=fields)
    assert result.status_code == 201
    obs_id = result.json()["observation"]["observation_id"]
    base = f"/api/v1/observations/{obs_id}"
    review = {"decision": "CONFIRMA", "actor_id": "fake", "actor_role": "SITE_MANAGER", "rationale": "Revisión humana"}
    spoof = {"X-Actor-Role": "SITE_MANAGER"}
    for path in ["/api/v1/subcontractors/scorecard", base + "/remediation/options", base + "/remediation/plan"]:
        assert client.get(path, headers=spoof).status_code == 403
    assert client.post(base + "/normative-review", json=review, headers=spoof).status_code == 403
    metadata["aguila_role"] = "SITE_MANAGER"
    assert client.get("/api/v1/subcontractors/scorecard").status_code == 200
    options = client.get(base + "/remediation/options")
    assert options.status_code == 200
    choice = {"option_id": options.json()["proposal"]["recomendacion_id"], "actor_id": "fake",
              "actor_role": "SITE_MANAGER", "rationale": "Revisión humana"}
    plan = client.post(base + "/remediation/plan", json=choice)
    assert plan.status_code == 200
    assert plan.json()["decision"]["plan"]["presupuesto"]["total_clp"] >= 0
    assert plan.json()["observation"]["status"] == "OPEN"
    assert client.post(base + "/normative-review", json=review).status_code == 200
    metadata["aguila_role"] = "INSPECTOR"
    for path in ["/api/v1/observations", "/api/v1/sessions/security_session"]:
        observation = next(o for o in client.get(path).json()["observations"] if o["observation_id"] == obs_id)
        assert observation["remediation_decision"] is None
    replay = client.post(url, data=fields)
    assert replay.status_code == 200
    assert replay.json()["observation"]["remediation_decision"] is None


def jpeg():
    buffer = io.BytesIO()
    Image.new("RGB", (320, 240), "gray").save(buffer, format="JPEG")
    return buffer.getvalue()


def large_dimensions_jpeg():
    data = bytearray(jpeg())
    marker = data.index(b"\xff\xc0")
    data[marker + 5:marker + 9] = b"\x13\x88\x13\x88"  # 5000 x 5000 in SOF0.
    return bytes(data)


@pytest.mark.parametrize("raw,status", [
    (b"not a jpeg", 422),
    (b"\xff\xd8\xffcorrupt image", 422),
    (large_dimensions_jpeg(), 422),
    (b"x" * 153601, 413),
], ids=["bad-magic", "corrupt-jpeg", "large-dimensions", "oversize"])
def test_upload_rejects_unsafe_bytes(tmp_path, monkeypatch, raw, status):
    client = client_for(tmp_path, monkeypatch, development=True)
    url = session_and_control(client)
    response = client.post(url, data={"op_id": "bad_photo", "outcome": "OBSERVED"},
                           files={"photo": ("capture.jpg", raw, "image/jpeg")})
    assert response.status_code == status
    assert not list(client.app.state.vault.evidence_dir.glob("*.jpg"))


def test_headers_docs_and_request_limits(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    for path, status in [("/api/v1/health", 200), ("/api/v1/observations", 401), ("/docs", 404), ("/openapi.json", 404)]:
        response = client.get(path)
        assert response.status_code == status
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["permissions-policy"] == "camera=(self), microphone=(self), geolocation=()"
        assert "content-security-policy" not in response.headers
    assert client.get("/api/v1/health").headers["cache-control"] == "no-store"
    oversized = client.post("/api/v1/auth/login", content=b"x" * (MAX_REQUEST_BYTES + 1))
    assert oversized.status_code == 413
    assert oversized.headers["x-content-type-options"] == "nosniff"
    invalid = client.post("/api/v1/auth/login", json={"email": {"private": "sensitive-marker"}})
    assert invalid.status_code == 422
    assert "sensitive-marker" not in invalid.text


def test_inference_health_only_exposes_status(monkeypatch):
    from scripts import inference_node

    original = httpx.AsyncClient
    monkeypatch.setattr(inference_node, "OLLAMA_URL", "http://private-inference:11434")
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(
        lambda request: httpx.Response(200, json={"models": [{"name": "private-model"}]}))))
    with TestClient(inference_node.app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}
        monkeypatch.setattr(inference_node, "NODE_TOKEN_REQUIRED", True)
        monkeypatch.setattr(inference_node, "NODE_TOKEN", "")
        payload = {"messages": [{"role": "user", "content": "prueba"}]}
        assert client.post("/chat", json=payload).status_code == 503
        monkeypatch.setattr(inference_node, "NODE_TOKEN", "test-token")
        assert client.post("/chat", json=payload).status_code == 401
        assert client.post("/chat", json=payload, headers={"Authorization": "Bearer invalid"}).status_code == 401


@pytest.mark.parametrize("unsafe", [
    "Presuriza la instalación sanitaria.",
    "Abre el tablero energizado.",
    "Hallazgo cerrado.",
    "El F30-1 permite liberar la retención.",
])
def test_visual_and_remediation_strip_unsafe_remote_text(monkeypatch, unsafe):
    original = httpx.AsyncClient

    def handle(request):
        payload = json.loads(request.content)
        schema = payload["format"]["title"]
        if schema == "PhotoRelevance":
            value = {"verdict": "MATCH"}
        elif schema == "DetailReview":
            value = {"visible": "Silicona de la tina. " + unsafe}
        else:
            value = {"status": "VISIBLE_NO_FINDING", "summary": unsafe, "rule_ids": ["CDT-SEL-01"]}
        return httpx.Response(200, json={"message": {"content": json.dumps(value)}})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handle)))
    service = VisualEvidenceService()
    service.enabled, service.url, service.model = True, "http://fake-node", "test-model"
    step = SimpleNamespace(step_code="SELLO_SILICONA_TINA", title="Sello", voice_prompt="Foto del sello")
    assessment = asyncio.run(service.evaluate(jpeg(), step, [{"rule_id": "CDT-SEL-01"}]))
    assert assessment["status"] == "NOT_EVALUABLE"
    assert unsafe not in assessment["summary"]
    relevance = asyncio.run(service.audit_photo(jpeg(), step, "Baño", ("site", "session", "step")))
    assert relevance["verdict"] == "UNCERTAIN"
    assert unsafe not in relevance["visible"]
    assert _clean(unsafe) is None
