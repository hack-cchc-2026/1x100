"""Regression tests for the distinction between usable evidence and conformity."""
import io
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from aguila.backend.app import AppSettings, create_app
from aguila.domain.evidence import evaluate_photo_quality


def _jpeg(size=(320, 240), flat=False):
    im = Image.new("RGB", size, (120, 120, 120))
    if not flat:
        draw = ImageDraw.Draw(im)
        for x in range(0, size[0], 10):
            for y in range(0, size[1], 10):
                draw.rectangle((x, y, x+9, y+9), fill=(20,20,20) if (x+y)//10%2 else (230,230,230))
    buf = io.BytesIO()
    im.save(buf, format="JPEG")
    return buf.getvalue()


def _client(tmp_path, monkeypatch, remote=False):
    monkeypatch.setenv("VLM_DRY_RUN", "false" if remote else "true")
    if remote:
        monkeypatch.setenv("AGUILA_INFERENCE_PROVIDER", "legacy")
        monkeypatch.setenv("AGUILA_INFERENCE_URL", "http://fake-node")
        monkeypatch.setenv("AGUILA_VLM_MODEL", "team-selected-test-model")
    return TestClient(create_app(AppSettings(development=True, db_path=tmp_path/"guard.db",
        evidence_dir=tmp_path/"evidence", seed_on_startup=False)))


def _control(client, step):
    snap = client.post("/api/v1/sessions", json={"session_id":"ses_guard_test","unit_id":"D-101"}).json()
    control = next(c for c in snap["controls"] if c["step_code"] == step)
    return f"/api/v1/sessions/ses_guard_test/controls/{control['instance_id']}/evaluate"


def _submit(client, url, op, **fields):
    return client.post(url, data={"op_id":op,"outcome":"CONFORMANT",**fields},
        files={"photo":("photo.jpg",_jpeg(),"image/jpeg")})


def test_tiny_sharp_image_and_flat_are_rejected():
    assert not evaluate_photo_quality(_jpeg((100, 100))).is_acceptable
    assert not evaluate_photo_quality(_jpeg(flat=True)).is_acceptable
    assert evaluate_photo_quality(_jpeg()).is_acceptable


def test_technical_quality_never_implies_conformity(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    url = _control(client, "SELLO_SILICONA_TINA")
    r = _submit(client, url, "op_guard_01")
    assert r.status_code == 201
    assert r.json()["control"]["control_state"] == "INCOMPLETE"
    assert r.json()["conformity_blockers"]
    assert r.json()["metrics"]["conformant_c"] == 0
    r = _submit(client, url, "op_guard_02", physical_confirmed="true")
    assert r.json()["control"]["control_state"] == "CONFORMANT"
    assert r.json()["visual_assessment"]["source"] == "NOT_EVALUATED"


def test_missing_bad_measurement_blocks_even_with_manual_attestation(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    url = _control(client, "DIFERENCIAL_Y_ROTULACION")
    r = _submit(client, url, "op_guard_03", physical_confirmed="true")
    assert r.json()["control"]["control_state"] == "INCOMPLETE"
    r = _submit(client, url, "op_guard_04", physical_confirmed="true",
                normative_inputs=json.dumps({"RIC-E03":{"aplica":True,"valores":{"sensibilidad_ma":99}}}))
    assert r.json()["control"]["control_state"] == "INCOMPLETE"
    assert any("RIC-E03" in b for b in r.json()["conformity_blockers"])


def test_remote_uses_image_and_step_rules_but_abstains_for_wrong_object(tmp_path, monkeypatch):
    # Simulated inference: verify that bytes and the real retrieved rule reach the node.
    original = httpx.AsyncClient
    def handle(request):
        body = json.loads(request.content)
        assert body["messages"][1]["images"][0]
        if body["format"]["title"] == "DetailReview":
            return httpx.Response(200, json={"message":{"content":json.dumps({"visible":"Sello de silicona de tina"})}})
        context = json.loads(body["messages"][1]["content"])
        if body["format"]["title"] == "PhotoRelevance":
            return httpx.Response(200, json={"message":{"content":json.dumps({"verdict":"MATCH"})}})
        assert any(r["rule_id"] == "CDT-SEL-01" for r in context["reglas_de_referencia"])
        return httpx.Response(200, json={"message":{"content":json.dumps({
            "status":"NOT_EVALUABLE","summary":"No se ve el sello.","rule_ids":["CDT-SEL-01"]
        })}})
    def fake_async_client(*args, **kwargs):
        return original(transport=httpx.MockTransport(handle))
    monkeypatch.setattr(httpx, "AsyncClient", fake_async_client)
    client = _client(tmp_path, monkeypatch, remote=True)
    url = _control(client, "SELLO_SILICONA_TINA")
    r = _submit(client, url, "op_guard_05", physical_confirmed="true")
    assert r.json()["visual_assessment"]["status"] == "NOT_EVALUABLE"
    assert r.json()["control"]["control_state"] == "INCOMPLETE"


def test_remote_missing_config_is_not_manual_approval(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch, remote=True)
    # Create a second app after removing model selection.
    monkeypatch.delenv("AGUILA_VLM_MODEL")
    client = TestClient(create_app(AppSettings(development=True, db_path=tmp_path/"missing.db",
        evidence_dir=tmp_path/"missing_ev", seed_on_startup=False)))
    r = _submit(client, _control(client, "SELLO_SILICONA_TINA"), "op_guard_06", physical_confirmed="true")
    assert r.json()["visual_assessment"]["status"] == "NOT_EVALUABLE"
    assert r.json()["control"]["control_state"] == "INCOMPLETE"


def test_rejected_photo_can_be_replaced_after_sync(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    url = _control(client, "SELLO_SILICONA_TINA")
    r = client.post(url, data={"op_id":"op_guard_bad","outcome":"CONFORMANT","physical_confirmed":"true"},
                    files={"photo":("blur.jpg",_jpeg(flat=True),"image/jpeg")})
    assert r.status_code == 422
    assert r.json()["aligned"] is False
    assert r.json()["control"]["control_state"] == "INCOMPLETE"
    assert r.json()["control"]["requires_recapture"] is True
    assert r.json()["photo_quality"]["is_acceptable"] is False
    assert "PHOTO" not in r.json()["control"]["provided_evidence"]
    r_offline = client.post(
        url,
        data={"op_id":"op_guard_bad_off","outcome":"CONFORMANT","physical_confirmed":"true","offline_sync":"true"},
        files={"photo":("blur.jpg",_jpeg(flat=True),"image/jpeg")},
    )
    assert r_offline.status_code == 201
    assert r_offline.json()["control"]["control_state"] == "INCOMPLETE"
    assert r_offline.json()["control"]["requires_recapture"] is True
    assert _submit(client, url, "op_guard_retake", physical_confirmed="true").json()["control"]["control_state"] == "CONFORMANT"


def test_fake_vision_result_with_invented_rule_cannot_approve(tmp_path, monkeypatch):
    original = httpx.AsyncClient
    def handle(request):
        if json.loads(request.content)["format"]["title"] == "DetailReview":
            return httpx.Response(200, json={"message":{"content":json.dumps({"visible":"Sello de silicona de tina"})}})
        if json.loads(request.content)["format"]["title"] == "PhotoRelevance":
            return httpx.Response(200, json={"message":{"content":json.dumps({"verdict":"MATCH"})}})
        return httpx.Response(200, json={"message":{"content":json.dumps({
            "status":"VISIBLE_NO_FINDING","summary":"Todo correcto","rule_ids":["INVENTADA"]
        })}})
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: original(transport=httpx.MockTransport(handle)))
    client = _client(tmp_path, monkeypatch, remote=True)
    r = _submit(client, _control(client, "SELLO_SILICONA_TINA"), "op_guard_07", physical_confirmed="true")
    assert r.json()["visual_assessment"]["status"] == "NOT_EVALUABLE"
    assert r.json()["control"]["control_state"] == "INCOMPLETE"


def test_user_finding_with_bad_photo_keeps_record_pending(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    url = _control(client, "SELLO_SILICONA_TINA")
    r = client.post(url, data={"op_id":"op_guard_finding","outcome":"OBSERVED","inspector_text":"Sello discontinuo."},
                    files={"photo":("blur.jpg",_jpeg(flat=True),"image/jpeg")})
    assert r.status_code == 201
    assert r.json()["observation"]["evidence_pending"]
    assert r.json()["control"]["control_state"] == "INCOMPLETE"
    assert "PHOTO" not in r.json()["control"]["provided_evidence"]


def test_chat_photo_through_node_and_voice(tmp_path, monkeypatch):
    """Only the final Ollama and Whisper calls are simulated."""
    import base64
    from scripts import inference_node

    monkeypatch.setattr(inference_node, "NODE_TOKEN", "")
    monkeypatch.setattr(inference_node, "OLLAMA_URL", "http://ollama-test")
    original = httpx.AsyncClient
    received = []

    async def transport(request):
        if request.url.path == "/transcribe":
            return httpx.Response(200, json={"text": "¿Qué ves en la foto?"})
        body = json.loads(request.content)
        if request.url.host == "fake-node":
            assert request.url.path == "/chat"
            async with original(transport=httpx.ASGITransport(app=inference_node.app),
                                base_url="http://node") as node:
                return await node.post("/chat", json=body)
        assert request.url.path == "/api/chat"
        received.append(body)
        if len(received) == 3:
            return httpx.Response(503)
        return httpx.Response(200, json={"message": {"content": json.dumps({
            "speech_reply": "Se aprecia una cuadrícula.", "action": "MARK_CONFORMANT",
        })}})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(transport)))
    client = _client(tmp_path, monkeypatch, remote=True)
    url = _control(client, "SELLO_SILICONA_TINA")
    form = {"session_id": "ses_guard_test", "instance_id": url.split("/")[-2]}
    for i in range(3):
        im = Image.open(io.BytesIO(_jpeg()))
        exif = Image.Exif()
        exif[270] = "private metadata"
        buf = io.BytesIO()
        im.save(buf, format="JPEG", exif=exif)
        files = {"photo": ("foto.jpg", buf.getvalue(), "image/jpeg")}
        if i == 1:
            files["audio"] = ("audio.webm", b"test", "audio/webm")
        data = form if i == 1 else {**form, "transcript_text": "¿Qué ves en la foto?"}
        result = client.post("/api/v1/agent/turn", data=data, files=files)
        assert result.status_code == 200, result.text
        reply = result.json()
        assert reply["action"] == "NONE" and not reply["requires_confirmation"]
        if i == 2:
            assert reply["image_model"] is None and "No se pudo" in reply["speech_reply"]
        else:
            assert reply["image_model"] == "team-selected-test-model"
            assert reply["engine"] == "REMOTE_LLM"
        payload = received[i]
        assert payload["model"] == "team-selected-test-model"
        message = payload["messages"][1]
        assert json.loads(message["content"])["estado_inspeccion"]["step_code"] == "SELLO_SILICONA_TINA"
        assert len(message["images"]) == 1
        clean = Image.open(io.BytesIO(base64.b64decode(message["images"][0])))
        assert not clean.getexif() and clean.size == im.size


def test_chat_photo_guards(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch, remote=True)
    url = _control(client, "SELLO_SILICONA_TINA")
    form = {"session_id": "ses_guard_test", "instance_id": url.split("/")[-2], "transcript_text": "Foto"}

    def send(photo, data):
        return client.post("/api/v1/agent/turn", data=data, files={"photo": ("x.jpg", photo, "image/jpeg")})

    assert send(_jpeg(), {**form, "instance_id": "incorrect"}).status_code == 422
    assert send(_jpeg(flat=True), form).status_code == 422
    assert send(b"bad", form).status_code == 422
    assert send(b"x" * 153601, form).status_code == 413
    client = _client(tmp_path, monkeypatch)
    assert send(_jpeg(), form).status_code == 503


def test_observed_photo_never_erases_human_finding(tmp_path, monkeypatch):
    original = httpx.AsyncClient
    calls = []

    def handle(req):
        calls.append(json.loads(req.content)["messages"][1]["images"])
        return httpx.Response(503)

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handle)))
    client = _client(tmp_path, monkeypatch, remote=True)
    url = _control(client, "SELLO_SILICONA_TINA")
    r = client.post(url, data={"op_id": "op_observed_image", "outcome": "OBSERVED",
                              "inspector_text": "Sello discontinuo."},
                    files={"photo": ("sello.jpg", _jpeg(), "image/jpeg")})
    assert r.status_code == 201 and len(calls) == 1
    assert r.json()["visual_assessment"]["status"] == "NOT_EVALUABLE"
    assert r.json()["observation"]["status"] == "OPEN"
    assert r.json()["observation"]["evidence_pending"]
    assert "PHOTO" not in r.json()["control"]["provided_evidence"]


def test_chat_accepts_up_to_4_photos_scaled_768_and_rejects_5(tmp_path, monkeypatch):
    import base64

    original = httpx.AsyncClient
    received = []

    from scripts import inference_node

    monkeypatch.setattr(inference_node, "NODE_TOKEN", "")
    monkeypatch.setattr(inference_node, "OLLAMA_URL", "http://ollama-test")

    async def handle(request):
        body = json.loads(request.content)
        if request.url.host == "fake-node":
            async with original(transport=httpx.ASGITransport(app=inference_node.app),
                                base_url="http://node") as node:
                return await node.post("/chat", json=body)
        assert request.url.path == "/api/chat"
        received.append(body)
        if len(received) == 2:
            return httpx.Response(503)
        return httpx.Response(200, json={"message": {"content": json.dumps({
            "speech_reply": "Se observa el sello.", "action": "OPEN_FINDING",
        })}})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handle)))
    client = _client(tmp_path, monkeypatch, remote=True)
    url = _control(client, "SELLO_SILICONA_TINA")
    form = {"session_id": "ses_guard_test", "instance_id": url.split("/")[-2], "transcript_text": "¿Qué ves?"}

    big_im = Image.new("RGB", (1024, 768), (120, 120, 120))
    draw = ImageDraw.Draw(big_im)
    for x in range(0, 1024, 64):
        for y in range(0, 768, 64):
            draw.rectangle((x, y, x + 63, y + 63), fill=(30, 30, 30) if (x + y) // 64 % 2 else (220, 220, 220))
    big_buf = io.BytesIO()
    big_im.save(big_buf, format="JPEG", quality=75)
    big = big_buf.getvalue()
    assert len(big) <= 153600
    files_3 = [("photos", (f"f{i}.jpg", big, "image/jpeg")) for i in range(3)]
    res = client.post("/api/v1/agent/turn", data=form, files=files_3)
    assert res.status_code == 200, res.text
    reply = res.json()
    assert reply["action"] == "NONE"
    assert reply["image_model"] == "team-selected-test-model"
    assert len(received) == 3
    assert all(len(req["messages"][1]["images"]) == 1 for req in received)
    imgs = [req["messages"][1]["images"][0] for req in received]
    assert "Foto 2: análisis no disponible" in reply["speech_reply"]
    assert "Foto 3: Se observa el sello." in reply["speech_reply"]
    for enc in imgs:
        im = Image.open(io.BytesIO(base64.b64decode(enc)))
        assert max(im.size) <= 768

    files_5 = [("photos", (f"f{i}.jpg", _jpeg(), "image/jpeg")) for i in range(5)]
    res_5 = client.post("/api/v1/agent/turn", data=form, files=files_5)
    assert res_5.status_code == 422


def test_evaluate_stores_extra_photos_and_rejects_over_4(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    url = _control(client, "SELLO_SILICONA_TINA")
    files = [
        ("photo", ("p1.jpg", _jpeg(), "image/jpeg")),
        ("extra_photos", ("p2.jpg", _jpeg((340, 240)), "image/jpeg")),
        ("extra_photos", ("p3.jpg", _jpeg((360, 240)), "image/jpeg")),
    ]
    r = client.post(
        url,
        data={"op_id": "op_multi_01", "outcome": "OBSERVED", "inspector_text": "Sello cortado."},
        files=files,
    )
    assert r.status_code == 201, r.text
    body = r.json()
    ev_urls = body["control"]["evidence_urls"]
    assert "PHOTO" in ev_urls and "PHOTO_2" in ev_urls and "PHOTO_3" in ev_urls

    too_many = [
        ("photo", ("p1.jpg", _jpeg(), "image/jpeg")),
        *[("extra_photos", (f"p{i}.jpg", _jpeg(), "image/jpeg")) for i in range(2, 6)],
    ]
    r_bad = client.post(
        url,
        data={"op_id": "op_multi_02", "outcome": "OBSERVED", "inspector_text": "Demasiadas."},
        files=too_many,
    )
    assert r_bad.status_code == 422


def _audit_client(tmp_path, monkeypatch, verdicts, assessments=None, detail="Silicona de la tina"):
    original = httpx.AsyncClient
    seen = []

    def handle(request):
        payload = json.loads(request.content)
        user = payload["messages"][-1]
        if payload["format"]["title"] == "DetailReview":
            assert "tina" not in user["content"].lower()
            assert len(user["images"]) == 1
            if detail is None:
                return httpx.Response(503)
            result = {"visible": detail}
        elif payload["format"]["title"] == "PhotoRelevance":
            assert len(user["images"]) == 1
            seen.append(json.loads(user["content"])["objetivo"])
            verdict = verdicts.pop(0)
            if verdict == "DOWN":
                return httpx.Response(503)
            result = {"verdict": verdict}
        else:
            assert len(user["images"]) == 1
            context = json.loads(user["content"])
            status = assessments.pop(0) if assessments is not None else "VISIBLE_NO_FINDING"
            result = {"status": status, "summary": "Vista del sello.",
                      "rule_ids": [r["rule_id"] for r in context["reglas_de_referencia"]]}
        return httpx.Response(200, json={"message": {"content": json.dumps(result)}})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handle)))
    client = _client(tmp_path, monkeypatch, remote=True)
    return client, _control(client, "SELLO_SILICONA_TINA"), seen


def test_relevance_rejects_wrong_object_without_storing_and_preserves_finding(tmp_path, monkeypatch):
    client, url, seen = _audit_client(tmp_path, monkeypatch, ["WRONG_OBJECT", "UNCERTAIN"], detail="Una junta")
    res_wrong = _submit(client, url, "op_wrong_object", physical_confirmed="true")
    assert res_wrong.status_code == 422
    result = res_wrong.json()
    assert result["aligned"] is False
    assert result["verdict"] == "WRONG_OBJECT"
    assert result["control"]["control_state"] == "INCOMPLETE"
    assert result["control"]["requires_recapture"] is True
    assert "PHOTO" not in result["control"]["provided_evidence"]
    assert "no corresponde" in result["rejection_reason"]
    result = _submit(client, url, "op_uncertain", outcome="OBSERVED", inspector_text="Sello roto").json()
    assert result["observation"]["evidence_pending"]
    assert "No se distingue" in result["agent_message"]
    assert len(list((tmp_path/"evidence").rglob("*.jpg"))) == 1
    assert "PENDING_PHOTO_1" in result["control"]["evidence_urls"]
    assert "PHOTO" not in result["control"]["provided_evidence"]
    assert result["control"]["control_state"] == "INCOMPLETE"
    assert result["photo_reviews"][0]["second_verdict"] == "UNCERTAIN"
    assert len(seen) == 2


def test_relevance_mixed_batch_keeps_matching_image_and_rechecks_other_step(tmp_path, monkeypatch):
    client, url, seen = _audit_client(tmp_path, monkeypatch, ["WRONG_OBJECT", "MATCH", "WRONG_OBJECT"])
    result = client.post(url, data={"op_id":"op_mixed_photos", "outcome":"CONFORMANT",
                                    "physical_confirmed":"true"},
                         files=[("photo", ("a.jpg", _jpeg(), "image/jpeg")),
                                ("extra_photos", ("b.jpg", _jpeg((360,240)), "image/jpeg"))]).json()
    assert result["control"]["control_state"] == "INCOMPLETE"
    assert list(result["control"]["evidence_urls"]) == ["PHOTO"]
    assert [x["verdict"] for x in result["photo_reviews"]] == ["WRONG_OBJECT", "MATCH"]
    snap = client.get("/api/v1/sessions/ses_guard_test").json()
    other = next(c for c in snap["controls"] if c["step_code"] == "CERAMICA_ADHERENCIA")
    endpoint = f"/api/v1/sessions/ses_guard_test/controls/{other['instance_id']}/photo-review"
    response = client.post(endpoint, files={"photo": ("b.jpg", _jpeg((360,240)), "image/jpeg")})
    assert response.json()["verdict"] == "WRONG_OBJECT"
    from aguila.backend.visual_evidence import PHOTO_TARGETS
    assert seen == [PHOTO_TARGETS["SELLO_SILICONA_TINA"]] * 2 + [PHOTO_TARGETS["CERAMICA_ADHERENCIA"]]


def test_relevance_outage_retry_and_preview_reuse(tmp_path, monkeypatch):
    client, url, seen = _audit_client(tmp_path, monkeypatch, ["DOWN", "MATCH"])
    assert _submit(client, url, "op_retry_audit", physical_confirmed="true").status_code == 503
    preview = client.post(url.replace("/evaluate", "/photo-review"),
                          files={"photo": ("a.jpg", _jpeg(), "image/jpeg")})
    assert preview.json()["verdict"] == "MATCH"
    result = _submit(client, url, "op_retry_audit", physical_confirmed="true").json()
    assert result["control"]["control_state"] == "CONFORMANT"
    assert len(seen) == 2


def test_secondary_view_prevents_false_conformity_and_survives_retry(tmp_path, monkeypatch):
    statuses = ["VISIBLE_NO_FINDING", "POSSIBLE_FINDING"] * 2
    client, url, _ = _audit_client(tmp_path, monkeypatch, ["MATCH", "MATCH"], statuses)
    files = [("photo", ("a.jpg", _jpeg(), "image/jpeg")),
             ("extra_photos", ("b.jpg", _jpeg((360, 240)), "image/jpeg"))]
    for i in range(2):
        response = client.post(url, data={"op_id": f"op_secondary_{i}", "outcome": "CONFORMANT",
                                          "physical_confirmed": "true"}, files=files if not i else None)
        assert response.status_code == 201, response.text
        result = response.json()
        assert result["control"]["control_state"] == "INCOMPLETE"
        assert result["visual_assessment"]["status"] == "POSSIBLE_FINDING"
        assert len(result["visual_assessment"]["photos"]) == 2
    assert not statuses


def test_uncertain_capture_is_retained_without_counting_as_valid(tmp_path, monkeypatch):
    client, url, _ = _audit_client(tmp_path, monkeypatch, ["UNCERTAIN", "MATCH"])
    result = _submit(client, url, "op_uncertain_1", physical_confirmed="true").json()
    assert result["control"]["control_state"] == "INCOMPLETE"
    assert "PENDING_PHOTO_1" in result["control"]["evidence_urls"]
    assert "PHOTO" not in result["control"]["provided_evidence"]
    retry = client.post(url, data={"op_id": "op_uncertain_2", "outcome": "CONFORMANT",
                                  "physical_confirmed": "true"}).json()
    assert retry["control"]["control_state"] == "INCOMPLETE"
    fresh = client.post(url, data={"op_id": "op_uncertain_3", "outcome": "CONFORMANT",
                                   "physical_confirmed": "true"},
                        files={"photo": ("new.jpg", _jpeg((380, 240)), "image/jpeg")}).json()
    assert fresh["control"]["control_state"] == "CONFORMANT"
    assert list(fresh["control"]["evidence_urls"]) == ["PHOTO"]


def test_second_read_recognizes_visible_object_without_confirming_control(tmp_path, monkeypatch):
    client, url, _ = _audit_client(tmp_path, monkeypatch, ["MATCH"])
    result = _submit(client, url, "op_detail_1", physical_confirmed="false").json()
    assert result["photo_reviews"][0]["visible"] == "Silicona de la tina"
    assert result["photo_reviews"][0]["verdict"] == "MATCH"
    assert result["control"]["control_state"] == "INCOMPLETE"


@pytest.mark.parametrize("detail", ["Junta entre baldosas", "No se ve silicona en la tina", None])
def test_unconfirmed_match_never_silently_approves(tmp_path, monkeypatch, detail):
    client, url, _ = _audit_client(tmp_path, monkeypatch, ["MATCH"], detail=detail)
    result = _submit(client, url, "op_detail_pending", physical_confirmed="true").json()
    assert result["photo_reviews"][0]["verdict"] == "UNCERTAIN"
    assert "PENDING_PHOTO_1" in result["control"]["evidence_urls"]
    assert result["control"]["control_state"] == "INCOMPLETE"


def test_visual_targets_cover_all_protocol_steps():
    from pathlib import Path
    import yaml
    from aguila.backend.visual_evidence import PHOTO_TARGETS, VISUAL_TERMS, corroborates

    protocol = yaml.safe_load((Path(__file__).parents[1] / "config/inspection_protocols.yaml").read_text(encoding="utf8"))
    codes = {s["step_code"] for room in protocol["rooms"].values() for s in room["steps"]}
    assert set(PHOTO_TARGETS) == set(VISUAL_TERMS) == codes
    assert corroborates("CERAMICA_ADHERENCIA", "Baldosas agrietadas")
    assert not corroborates("PENDIENTE_DESAGUE", "Tubería de desagüe de lavamanos")
    assert not corroborates("DIFERENCIAL_Y_ROTULACION", "Tres interruptores sueltos")


def test_inference_node_chat_accepts_up_to_4_images_and_rejects_5(monkeypatch):
    from fastapi.testclient import TestClient
    from scripts import inference_node

    captured = []
    original = httpx.AsyncClient

    async def handle(request):
        assert request.url.path == "/api/chat"
        captured.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": "ok"}})

    monkeypatch.setattr(inference_node, "NODE_TOKEN", "")
    monkeypatch.setattr(inference_node, "OLLAMA_URL", "http://ollama-test")
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handle)))

    node_client = TestClient(inference_node.app)
    res_4 = node_client.post(
        "/chat",
        json={
            "model": "gemma4:e2b",
            "messages": [{"role": "user", "content": "Revisa estas 4 fotos", "images": ["a", "b", "c", "d"]}],
        },
    )
    assert res_4.status_code == 200, res_4.text
    assert len(captured) == 1
    assert captured[0]["messages"][0]["images"] == ["a", "b", "c", "d"]

    res_5 = node_client.post(
        "/chat",
        json={
            "model": "gemma4:e2b",
            "messages": [{"role": "user", "content": "5 fotos", "images": ["a", "b", "c", "d", "e"]}],
        },
    )
    assert res_5.status_code == 422


@pytest.mark.parametrize(("description", "expected"), [
    ("Muro blanco liso sin manchas ni rayas.", True),
    ("Se aprecia una pared clara sin defectos, con zócalo.", True),
    ("No se ven puertas ni ventanas, pero se distingue un muro blanco.", True),
    ("Una ventana cerrada con marco blanco.", True),
    ("No hay puertas, ventanas ni paredes. Solo un mueble.", False),
    ("No se distingue una pared ni una ventana.", False),
    ("Mancha en el piso, no se ve pintura ni muro.", False),
    ("Pintura no visible, solo un mueble.", False),
])
def test_bedroom_visible_objects_and_negative_descriptions(description, expected):
    from aguila.backend.visual_evidence import corroborates

    assert corroborates("PUERTAS_VENTANAS_Y_PINTURA", description) is expected


@pytest.mark.parametrize("detail_available", [True, False])
def test_bedroom_long_second_read_and_clear_failure(tmp_path, monkeypatch, detail_available):
    original = httpx.AsyncClient
    description = (
        "Se distingue un muro blanco de terminación lisa, sin manchas evidentes. "
        "El paño presenta una esquina visible y un zócalo claro. "
        "También se aprecia el encuentro de la pared con el cielo y el borde de una ventana, "
        "con iluminación lateral suficiente para observar sus superficies."
    )
    assert 140 < len(description) < 600

    def respond(request):
        payload = json.loads(request.content)
        if payload["format"]["title"] == "PhotoRelevance":
            value = {"verdict": "MATCH"}
        elif payload["format"]["title"] == "DetailReview":
            if not detail_available:
                return httpx.Response(503)
            value = {"visible": description}
        else:
            raise AssertionError("Unexpected schema")
        return httpx.Response(200, json={"message": {"content": json.dumps(value)}})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(respond)))
    client = _client(tmp_path, monkeypatch, remote=True)
    url = _control(client, "PUERTAS_VENTANAS_Y_PINTURA").replace("/evaluate", "/photo-review")
    response = client.post(url, files={"photo": ("paint.jpg", _jpeg(), "image/jpeg")})
    assert response.status_code == 200
    review = response.json()
    assert review["initial_verdict"] == "MATCH"
    if detail_available:
        assert review["verdict"] == "MATCH"
        assert review["visible"] == description
    else:
        assert review["verdict"] == "UNCERTAIN"
        assert "segunda lectura no se completó" in review["message"]

    flat = client.post(url, files={"photo": ("flat.jpg", _jpeg(flat=True), "image/jpeg")})
    assert flat.status_code == 422
    assert flat.json()["aligned"] is False
    assert flat.json()["verdict"] == "QUALITY"
    assert "nitidez" in flat.json()["rejection_reason"]
