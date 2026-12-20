"""Suite de 12 escenarios exigidos por PROMPT_MAESTRO_AGUILA_2_0_R3.md."""

from __future__ import annotations

import io
import json
import wave
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from aguila.backend.app import AppSettings, create_app
from aguila.domain.acoustic import analyze_ceramic_tap_wav
from aguila.domain.evidence import EvidenceVault, evaluate_photo_quality
from aguila.domain.models import ControlInstance
from aguila.domain.session_engine import compute_session_metrics

REPO_ROOT = Path(__file__).resolve().parents[1]


def _sharp_jpeg(seed_color: tuple[int, int, int] = (25, 25, 25)) -> bytes:
    img = Image.new("RGB", (320, 240), (150, 150, 150))
    draw = ImageDraw.Draw(img)
    for x in range(0, 320, 20):
        for y in range(0, 240, 20):
            draw.rectangle(
                [x, y, x + 20, y + 20],
                fill=seed_color if ((x + y) // 20) % 2 == 0 else (235, 235, 235),
            )
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _flat_blurry_jpeg() -> bytes:
    img = Image.new("RGB", (320, 240), (120, 120, 120))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def _wav_pcm16(freq_hz: float = 450.0, amplitude: float = 12000.0, sr: int = 16000) -> bytes:
    t = np.arange(int(0.5 * sr)) / sr
    signal = amplitude * np.sin(2.0 * np.pi * freq_hz * t)
    samples = np.clip(signal, -32767, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(samples.tobytes())
    return buf.getvalue()


def _make_app(tmp_path: Path, contracts_path: Path | None = None):
    settings = AppSettings(
        development=True,
        db_path=tmp_path / "r3.db",
        evidence_dir=tmp_path / "evidence",
        protocols_path=REPO_ROOT / "config" / "inspection_protocols.yaml",
        contracts_path=contracts_path or (REPO_ROOT / "config" / "subcontractor_contracts.yaml"),
        seed_fixture_path=REPO_ROOT / "data" / "fixtures" / "seed_inspections.json",
        offline_mode=True,
        seed_on_startup=False,
    )
    return create_app(settings=settings)


def test_r3_reference_case_30_controls_v1_partial_and_v2_complete() -> None:
    """Caso de referencia §3: 30 aplicables, 23 conformes, 4 obs, 3 pend -> 90,0% / 85,2%; luego 100% / 76,7%."""
    base = dict(
        session_id="ses_ref",
        room_code="BANO_PRINCIPAL",
        step_order=1,
        title="Control",
        capture_mode="PHOTO_VLM",
        specialty="REVESTIMIENTOS",
        severity="HIGH",
        voice_prompt="Revisar",
        tolerance_ref="CDT",
        remediation_template="Corregir",
        updated_at="2026-12-18T18:00:00-03:00",
    )
    instances: list[ControlInstance] = []
    for i in range(23):
        instances.append(ControlInstance(instance_id=f"c{i}", step_code=f"S{i}", control_state="CONFORMANT", **base))
    for i in range(4):
        instances.append(ControlInstance(instance_id=f"o{i}", step_code=f"O{i}", control_state="OBSERVED", **base))
    for i in range(3):
        instances.append(ControlInstance(instance_id=f"p{i}", step_code=f"P{i}", control_state="PENDING", **base))

    m_v1 = compute_session_metrics(instances)
    assert (m_v1.applicable_a, m_v1.conformant_c, m_v1.observed_o, m_v1.evaluated_e, m_v1.pending_p) == (30, 23, 4, 27, 3)
    assert m_v1.completeness_pct == 90.0
    assert m_v1.compliance_pct == 85.2

    # Completar los 3 pendientes como observados.
    updated = [
        inst.model_copy(update={"control_state": "OBSERVED"}) if inst.control_state == "PENDING" else inst
        for inst in instances
    ]
    m_v2 = compute_session_metrics(updated)
    assert (m_v2.applicable_a, m_v2.conformant_c, m_v2.observed_o, m_v2.evaluated_e, m_v2.pending_p) == (30, 23, 7, 30, 0)
    assert m_v2.completeness_pct == 100.0
    assert m_v2.compliance_pct == 76.7


def test_r3_visit_without_defects_zero_evaluated_and_not_applicable(tmp_path: Path) -> None:
    """Cubre visita sin hallazgos (100/100), cero evaluados ('Sin base de cálculo') y NA excluido de A."""
    app = _make_app(tmp_path)
    sharp = _sharp_jpeg()
    wav = _wav_pcm16(450.0)

    with TestClient(app) as client:
        s_resp = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_clean_01", "unit_id": "DEPTO-101", "inspector_id": "Felipe"},
        )
        assert s_resp.status_code == 201
        snap = s_resp.json()
        # Cero evaluados -> "Sin base de cálculo".
        assert snap["metrics"]["applicable_a"] == 9
        assert snap["metrics"]["evaluated_e"] == 0
        assert snap["metrics"]["compliance_label"] == "Sin base de cálculo"

        # Marcar 1 control como NOT_APPLICABLE justificado -> sale de A (8 aplicables, 1 NA).
        controls = snap["controls"]
        na_ctrl = next(c for c in controls if c["step_code"] == "CERAMICA_MURO_COCINA")
        r_na = client.post(
            f"/api/v1/sessions/ses_clean_01/controls/{na_ctrl['instance_id']}/evaluate",
            data={"op_id": "op_na_01", "outcome": "NOT_APPLICABLE", "reason": "Cocina abierta sin cerámica en muro"},
        )
        assert r_na.status_code == 201
        assert r_na.json()["metrics"]["applicable_a"] == 8
        assert r_na.json()["metrics"]["not_applicable_na"] == 1

        # Conformidad: atestación personal + mediciones requeridas, nunca solo foto.
        definitions = client.get("/api/v1/protocols").json()["normative_checks"]
        for idx, ctrl in enumerate(controls):
            if ctrl["instance_id"] == na_ctrl["instance_id"]:
                continue
            files = {"photo": ("ok.jpg", sharp, "image/jpeg")}
            if "AUDIO_TAP" in ctrl["required_evidence"]:
                files["audio"] = ("tap.wav", wav, "audio/wav")
            r = client.post(
                f"/api/v1/sessions/ses_clean_01/controls/{ctrl['instance_id']}/evaluate",
                data={
                    "op_id": f"op_ok_{idx:02d}",
                    "outcome": "CONFORMANT",
                    "physical_confirmed": "true",
                    "normative_inputs": json.dumps({
                        rule["rule_id"]: {"aplica": True, "valores": {
                            m["key"]: m["limit"] for m in rule["measures"]
                        }} for rule in definitions[ctrl["step_code"]]
                    }),
                },
                files=files,
            )
            assert r.status_code == 201

        final_snap = client.get("/api/v1/sessions/ses_clean_01").json()
        assert final_snap["metrics"]["applicable_a"] == 8
        assert final_snap["metrics"]["conformant_c"] == 8
        assert final_snap["metrics"]["observed_o"] == 0
        assert final_snap["metrics"]["completeness_pct"] == 100.0
        assert final_snap["metrics"]["compliance_pct"] == 100.0


def test_r3_missing_photo_exact_prompt_two_findings_blur_pause_and_idempotency(tmp_path: Path) -> None:
    """Cubre prompt exacto de foto faltante, 2 hallazgos en 1 control (O==1), foto borrosa, pausa/reanuda e idempotencia 200/409."""
    app = _make_app(tmp_path)
    sharp = _sharp_jpeg()
    blurry = _flat_blurry_jpeg()
    wav = _wav_pcm16(450.0)

    with TestClient(app) as client:
        s = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_bano_402", "unit_id": "DEPTO-402", "room_codes": ["BANO_PRINCIPAL"]},
        ).json()
        cer = next(c for c in s["controls"] if c["step_code"] == "CERAMICA_ADHERENCIA")
        cid = cer["instance_id"]

        # 1. Audio sin foto -> mensaje exacto Rev 3 §2 + hallazgo guardado en PENDING_REVIEW + control INCOMPLETE.
        r_audio = client.post(
            f"/api/v1/sessions/ses_bano_402/controls/{cid}/evaluate",
            data={"op_id": "op_cer_audio_1", "outcome": "OBSERVED", "inspector_text": "Palmeta hueca junto a tina."},
            files={"audio": ("tap.wav", wav, "audio/wav")},
        )
        assert r_audio.status_code == 201
        assert r_audio.json()["agent_message"] == (
            "Ya guardé el audio. Falta la foto del paño. ¿La tomamos ahora o dejamos este punto pendiente?"
        )
        assert r_audio.json()["control"]["control_state"] == "INCOMPLETE"
        assert r_audio.json()["observation"]["evidence_pending"] is True
        assert r_audio.json()["observation"]["review_status"] == "PENDING_REVIEW"

        # 2. Idempotencia: mismo op_id + mismo contenido -> 200 sin duplicar; distinto contenido -> 409.
        r_replay = client.post(
            f"/api/v1/sessions/ses_bano_402/controls/{cid}/evaluate",
            data={"op_id": "op_cer_audio_1", "outcome": "OBSERVED", "inspector_text": "Palmeta hueca junto a tina."},
            files={"audio": ("tap.wav", wav, "audio/wav")},
        )
        assert r_replay.status_code == 200
        assert r_replay.json()["idempotent_replay"] is True

        r_conflict = client.post(
            f"/api/v1/sessions/ses_bano_402/controls/{cid}/evaluate",
            data={"op_id": "op_cer_audio_1", "outcome": "CONFORMANT", "inspector_text": "Texto alterado."},
            files={"audio": ("tap.wav", wav, "audio/wav")},
        )
        assert r_conflict.status_code == 409

        # 3. Foto borrosa -> 422 sin perder el audio guardado.
        r_blur = client.post(
            f"/api/v1/sessions/ses_bano_402/controls/{cid}/evaluate",
            data={"op_id": "op_cer_blur", "outcome": "OBSERVED"},
            files={"photo": ("bad.jpg", blurry, "image/jpeg")},
        )
        assert r_blur.status_code == 422
        assert "AUDIO_TAP" in client.get("/api/v1/sessions/ses_bano_402").json()["controls"][0]["provided_evidence"]

        # 4. Pausa y reanudación preserva estado confirmado.
        assert client.post("/api/v1/sessions/ses_bano_402/pause").json()["session"]["status"] == "PAUSED"
        resumed = client.post("/api/v1/sessions/ses_bano_402/resume").json()
        assert resumed["session"]["status"] == "IN_PROGRESS"

        # 5. Segundo hallazgo con foto nítida en la misma instancia -> 2 observaciones pero O == 1.
        r_photo = client.post(
            f"/api/v1/sessions/ses_bano_402/controls/{cid}/evaluate",
            data={"op_id": "op_cer_photo_2", "outcome": "OBSERVED", "inspector_text": "Fisura en esquina opuesta."},
            files={"photo": ("ok.jpg", sharp, "image/jpeg")},
        )
        assert r_photo.status_code == 201
        assert r_photo.json()["control"]["control_state"] == "OBSERVED"
        assert r_photo.json()["metrics"]["observed_o"] == 1
        snap_after = client.get("/api/v1/sessions/ses_bano_402").json()
        assert len(snap_after["observations"]) == 2


def test_r3_missing_manager_missing_contract_and_human_review_rbac(tmp_path: Path) -> None:
    """Cubre encargado ausente, contrato ausente (no bloquea P0) y RBAC en cierre humano."""
    no_contract = tmp_path / "empty_contracts.yaml"
    no_contract.write_text('contracts_version: "0.0.0"\ncontracts: []\n', encoding="utf-8")
    app = _make_app(tmp_path, contracts_path=no_contract)
    sharp = _sharp_jpeg()

    with TestClient(app) as client:
        # Sin rol autorizado -> 403 al modificar/eliminar asignación de encargado.
        assert client.delete("/api/v1/sites/OBRA-LOS-CASTANOS/assignment").status_code == 403
        assert (
            client.delete(
                "/api/v1/sites/OBRA-LOS-CASTANOS/assignment",
                headers={"X-Actor-Role": "INSPECTOR"},
            ).status_code
            == 403
        )
        # Eliminar asignación de encargado con rol autorizado para probar advertencia.
        assert (
            client.delete(
                "/api/v1/sites/OBRA-LOS-CASTANOS/assignment",
                headers={"X-Actor-Role": "SITE_MANAGER"},
            ).status_code
            == 200
        )
        s = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_nocontract", "unit_id": "DEPTO-901", "room_codes": ["BANO_PRINCIPAL"]},
        ).json()
        sello = next(c for c in s["controls"] if c["step_code"] == "SELLO_SILICONA_TINA")

        r_obs = client.post(
            f"/api/v1/sessions/ses_nocontract/controls/{sello['instance_id']}/evaluate",
            data={"op_id": "op_nc_01", "outcome": "OBSERVED", "inspector_text": "Sello cortado."},
            files={"photo": ("sello.jpg", sharp, "image/jpeg")},
        )
        assert r_obs.status_code == 201
        assert r_obs.json()["recipient_warning"] == "Falta asignar encargado"
        assert r_obs.json()["observation"]["contract_match_verified"] is False
        assert r_obs.json()["observation"]["delivery_status"] == "PENDING_RECIPIENT"
        obs_id = r_obs.json()["observation"]["observation_id"]

        # Informe parcial también marca encargado faltante.
        rep = client.post("/api/v1/sessions/ses_nocontract/reports", json={}).json()
        assert rep["report_state"] == "PARTIAL"
        assert rep["recipient_warning"] == "Falta asignar encargado"

        # Foto posterior NO cierra automáticamente.
        c_resp = client.post(
            f"/api/v1/observations/{obs_id}/close",
            data={"closure_note": "Sello reaplicado."},
            files={"photo": ("after.jpg", sharp, "image/jpeg")},
        )
        assert c_resp.status_code == 200, c_resp.text
        assert c_resp.json()["auto_closed"] is False
        assert c_resp.json()["observation"]["review_status"] == "CLOSURE_EVIDENCE_ATTACHED"

        # Inspector no puede cerrar -> 403.
        forbidden = client.post(
            f"/api/v1/observations/{obs_id}/review",
            json={"decision": "APPROVE_CLOSE", "actor_id": "Felipe", "actor_role": "INSPECTOR", "rationale": "Intento"},
        )
        assert forbidden.status_code == 403

        # Rol autorizado cierra -> CLOSED_BY_HUMAN.
        ok = client.post(
            f"/api/v1/observations/{obs_id}/review",
            json={"decision": "APPROVE_CLOSE", "actor_id": "Rodrigo", "actor_role": "SITE_MANAGER", "rationale": "Revisado OK."},
        )
        assert ok.status_code == 200
        assert ok.json()["observation"]["review_status"] == "CLOSED_BY_HUMAN"

        # Header no autorizado bloquea incluso si el body dice SITE_MANAGER.
        spoofed = client.post(
            f"/api/v1/observations/{obs_id}/review",
            headers={"X-Actor-Role": "INSPECTOR"},
            json={"decision": "REOPEN", "actor_id": "Otro", "actor_role": "SITE_MANAGER", "rationale": "Spoof"},
        )
        assert spoofed.status_code == 403


def test_r3_audio_clipping_and_evidence_hash_no_overwrite(tmp_path: Path) -> None:
    """Verifica detección de clipping acústico y rechazo de sobrescritura SHA-256 distinta."""
    clipped = _wav_pcm16(freq_hz=450.0, amplitude=45000.0)
    res = analyze_ceramic_tap_wav(clipped)
    assert res.clipping_detected is True
    assert res.classification == "INCONCLUSIVE_NOISE"

    # EXIF transpose + atomic write + no overwrite with different hash.
    vault = EvidenceVault(tmp_path / "vault")
    img_a = _sharp_jpeg((20, 20, 20))
    img_b = _sharp_jpeg((90, 10, 10))
    assert evaluate_photo_quality(img_a).is_acceptable
    saved_1 = vault.save_jpeg("ev_fixed_01", img_a)
    saved_same = vault.save_jpeg("ev_fixed_01", img_a)
    assert saved_1.sha256 == saved_same.sha256
    with pytest.raises(FileExistsError):
        vault.save_jpeg("ev_fixed_01", img_b)


def test_r3_two_distinct_wavs_no_collision_and_finding_without_text(tmp_path: Path) -> None:
    """Regresión: 2 audios WAV distintos no colisionan y hallazgo sin foto/texto sí se crea."""
    app = _make_app(tmp_path)
    wav_a = _wav_pcm16(freq_hz=450.0, amplitude=12000.0)
    wav_b = _wav_pcm16(freq_hz=2300.0, amplitude=11000.0)

    with TestClient(app) as client:
        s = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_audio_distinct", "unit_id": "DEPTO-405", "room_codes": ["BANO_PRINCIPAL", "COCINA"]},
        ).json()
        cer_bano = next(c for c in s["controls"] if c["step_code"] == "CERAMICA_ADHERENCIA")
        cer_cocina = next(c for c in s["controls"] if c["step_code"] == "CERAMICA_MURO_COCINA")

        r1 = client.post(
            f"/api/v1/sessions/ses_audio_distinct/controls/{cer_bano['instance_id']}/evaluate",
            data={"op_id": "op_wav_1", "outcome": "OBSERVED", "inspector_text": ""},
            files={"audio": ("tap1.wav", wav_a, "audio/wav")},
        )
        assert r1.status_code == 201
        assert r1.json()["control"]["control_state"] == "INCOMPLETE"
        assert r1.json()["observation"] is not None
        assert r1.json()["observation"]["review_status"] == "PENDING_REVIEW"
        assert r1.json()["observation"]["evidence_pending"] is True

        r2 = client.post(
            f"/api/v1/sessions/ses_audio_distinct/controls/{cer_cocina['instance_id']}/evaluate",
            data={"op_id": "op_wav_2", "outcome": "CONFORMANT", "inspector_text": ""},
            files={"audio": ("tap2.wav", wav_b, "audio/wav")},
        )
        assert r2.status_code == 201
        url_1 = r1.json()["control"]["evidence_urls"]["AUDIO_TAP"]
        url_2 = r2.json()["control"]["evidence_urls"]["AUDIO_TAP"]
        assert url_1 != url_2
        assert client.get(url_1).status_code == 200
        assert client.get(url_2).status_code == 200

def test_phone_comparison_is_advisory_and_replayed(tmp_path: Path) -> None:
    with TestClient(_make_app(tmp_path)) as client:
        path = "/api/v1/sessions"
        snap = client.post(path, json={"session_id": "ses_sample", "unit_id": "402",
                                      "room_codes": ["BANO_PRINCIPAL"]}).json()
        inst = snap["controls"][0]["instance_id"]
        route = f"{path}/ses_sample/controls/{inst}/evaluate"
        data = {"op_id": "op_sample", "outcome": "OBSERVED", "inspector_text": "Verificar",
                "local_comparison": "DIFFERENT", "reference_id": "ref_123"}
        files = {"audio": ("sample.wav", _wav_pcm16(), "audio/wav")}
        first = client.post(route, data=data, files=files).json()["observation"]
        assert first["local_comparison"] == "DIFFERENT"
        assert first["review_status"] == "PENDING_REVIEW"
        assert first["acoustic_classification"] is None
        assert client.post(route, data=data, files=files).status_code == 200
        assert client.post(route, data={**data, "reference_id": "ref_456"}, files=files).status_code == 409
        report = client.post(path+"/ses_sample/reports", json={}).json()
        assert report["findings"][0]["reference_id"] == "ref_123"


def test_tap_suggestion_reaches_report_with_inspector_decision(tmp_path: Path) -> None:
    """El golpe deja de ser solo un aviso: entra al informe con la decisión del inspector."""
    with TestClient(_make_app(tmp_path)) as client:
        path = "/api/v1/sessions"
        snap = client.post(path, json={"session_id": "ses_tap_rep", "unit_id": "402",
                                      "room_codes": ["BANO_PRINCIPAL"]}).json()
        inst = snap["controls"][0]["instance_id"]
        route = f"{path}/ses_tap_rep/controls/{inst}/evaluate"
        files = {"audio": ("tap.wav", _wav_pcm16(), "audio/wav")}
        data = {"op_id": "op_tap_rep", "outcome": "OBSERVED", "inspector_text": "Revisar paño",
                "local_comparison": "DIFFERENT", "reference_id": "ref_9", "tap_decision": "REJECTED"}
        res = client.post(route, data=data, files=files)
        assert res.status_code == 201
        check = res.json()["control"]["acoustic_check"]
        assert check["comparison"] == "DIFFERENT"
        assert check["inspector_decision"] == "REJECTED"
        assert "Suena distinto" in check["comparison_text"]
        assert "hueco" not in check["comparison_text"].lower()
        assert res.json()["observation"]["tap_decision"] == "REJECTED"
        # Cambiar la decisión con el mismo op_id es otro contenido: conflicto.
        assert client.post(route, data={**data, "tap_decision": "ACCEPTED"}, files=files).status_code == 409

        report = client.post(path + "/ses_tap_rep/reports", json={}).json()
        assert report["acoustic_notice"] and "sugerencia" in report["acoustic_notice"]
        [item] = report["acoustic_exam"]
        assert item["instance_id"] == inst
        assert item["inspector_decision"] == "REJECTED"
        assert "no está de acuerdo" in item["decision_text"]
        assert report["findings"][0]["tap_check"]["comparison"] == "DIFFERENT"


def test_tap_decision_requires_comparison_with_reference(tmp_path: Path) -> None:
    with TestClient(_make_app(tmp_path)) as client:
        path = "/api/v1/sessions"
        snap = client.post(path, json={"session_id": "ses_tap_nr", "unit_id": "402",
                                      "room_codes": ["BANO_PRINCIPAL"]}).json()
        inst = snap["controls"][0]["instance_id"]
        route = f"{path}/ses_tap_nr/controls/{inst}/evaluate"
        files = {"audio": ("tap.wav", _wav_pcm16(), "audio/wav")}
        bad = client.post(route, data={"op_id": "op_nr", "outcome": "OBSERVED", "inspector_text": "x",
                                       "local_comparison": "NO_REFERENCE", "tap_decision": "ACCEPTED"},
                          files=files)
        assert bad.status_code == 422
        ok = client.post(route, data={"op_id": "op_nr2", "outcome": "OBSERVED", "inspector_text": "x",
                                      "local_comparison": "NO_REFERENCE"}, files=files)
        assert ok.status_code == 201
        check = ok.json()["control"]["acoustic_check"]
        assert check["comparison"] == "NO_REFERENCE" and check["inspector_decision"] is None
        report = client.post(path + "/ses_tap_nr/reports", json={}).json()
        assert "no se comparó" in report["acoustic_exam"][0]["comparison_text"]


def test_single_bedroom_partial_then_retry_without_duplicate(tmp_path: Path) -> None:
    with TestClient(_make_app(tmp_path)) as client:
        url = "/api/v1/sessions/ses_302"
        snap = client.post("/api/v1/sessions", json={
            "session_id": "ses_302", "unit_id": "DEPTO-302", "room_codes": ["DORMITORIO_ESTAR"]
        }).json()
        cid = snap["next_control"]["instance_id"]
        evaluate = f"{url}/controls/{cid}/evaluate"
        client.post(evaluate, data={"op_id": "op_defer_302", "outcome": "DEFERRED", "reason": "Volver"})
        snap = client.get(url).json()
        assert snap["next_control"] is None
        assert snap["metrics"]["pending_p"] == 1
        assert snap["omitted_controls"][0]["control_state"] == "DEFERRED"
        assert client.post(url + "/reports", json={}).json()["report_state"] == "PARTIAL"

        data = {"outcome": "OBSERVED", "inspector_text": "Pintura saltada"}
        for attempt in range(2):
            result = client.post(evaluate, data={**data, "op_id": f"op_302_missing_{attempt}"})
            assert result.status_code == 201
            assert result.json()["control"]["control_state"] == "INCOMPLETE"
            assert result.json()["next_control"] is None
        snap = client.get(url).json()
        assert len(snap["observations"]) == 1
        prior = snap["observations"][0]
        assert prior["evidence_pending"]
        assert snap["metrics"]["pending_p"] == 1
        assert snap["metrics"]["conformant_c"] == 0
        result = client.post(evaluate, data={**data, "op_id": "op_302_photo"},
                             files={"photo": ("ok.jpg", _sharp_jpeg(), "image/jpeg")})
        assert result.status_code == 201
        snap = client.get(url).json()
        assert snap["next_control"] is None
        assert snap["metrics"]["observed_o"] == 1
        assert snap["metrics"]["pending_p"] == 0
        assert len(snap["observations"]) == 1
        updated = snap["observations"][0]
        assert updated["observation_id"] == prior["observation_id"]
        assert updated["created_at"] == prior["created_at"]
        assert updated["evidence_before_url"] and not updated["evidence_pending"]
        assert updated["status"] == "OPEN"


def test_two_bedrooms_only_unvisited_advance(tmp_path: Path) -> None:
    with TestClient(_make_app(tmp_path)) as client:
        url = "/api/v1/sessions/ses_rooms"
        snap = client.post("/api/v1/sessions", json={
            "session_id": "ses_rooms", "unit_id": "DEPTO-302",
            "plan": {"filename": "A101.pdf", "sha256": "a" * 64, "revision": "C",
                     "confirmed": True, "protocol_version": "1.0.0", "rooms": [
                         {"label": f"Dormitorio {n}", "page": 1, "room_code": "DORMITORIO_ESTAR"}
                         for n in (1, 2)]}
        }).json()
        for n in (1, 2):
            ctrl = snap["next_control"]
            assert ctrl["room_label"] == f"Dormitorio {n}"
            result = client.post(f"{url}/controls/{ctrl['instance_id']}/evaluate",
                                 data={"op_id": f"op_room_{n}", "outcome": "OBSERVED", "inspector_text": "Pintura"})
            assert result.status_code == 201
            snap = client.get(url).json()
        assert snap["next_control"] is None
        assert len(snap["observations"]) == snap["metrics"]["pending_p"] == 2
