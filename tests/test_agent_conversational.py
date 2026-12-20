"""Pruebas del catálogo normativo offline y del agente conversacional híbrido."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from aguila.backend.app import AppSettings, create_app
from aguila.domain.normativa_catalog import NormativeCatalog


def test_normativa_catalog_loads_all_111_migrations_plus_cdt() -> None:
    catalog = NormativeCatalog.from_migrations_dir(Path("supabase/migrations"))
    assert len(catalog.rules) == 114
    cdt = [r for r in catalog.rules if r.rule_id.startswith("CDT-")]
    sql_rules = [r for r in catalog.rules if not r.rule_id.startswith("CDT-")]
    assert len(cdt) == 3
    assert len(sql_rules) == 111
    assert all(r.is_draft for r in sql_rules)


def test_normativa_search_chilean_synonyms_and_safety() -> None:
    catalog = NormativeCatalog.from_migrations_dir(Path("supabase/migrations"))
    assert catalog.search("cerámica soplada y ceja")[0].rule_id == "CDT-CER-01"
    assert catalog.search("enchufe cerca de ducha")[0].rule_id == "RIC-E01"
    assert catalog.search("prueba de presión manómetro")[0].rule_id == "RIDAA-R03"
    assert catalog.search("altura lavamanos baño accesible")[0].rule_id == "OGUC-A15"


def test_agent_turn_normative_query_finding_and_safety_guardrail(tmp_path: Path) -> None:
    app = create_app(
        AppSettings(
            db_path=tmp_path / "agent.db",
            evidence_dir=tmp_path / "ev",
            development=True,
            offline_mode=True,
            seed_on_startup=False,
        )
    )
    client = TestClient(app)

    status = client.get("/api/v1/agent/status")
    assert status.status_code == 200
    assert status.json()["rules_loaded"] == 114

    # Crear sesión para probar resume_prompt contextual
    ses = client.post(
        "/api/v1/sessions",
        json={
            "site_id": "OBRA-LOS-CASTANOS",
            "unit_id": "DEPTO-402",
            "room_codes": ["BANO_PRINCIPAL"],
            "inspector_id": "Felipe",
        },
    ).json()
    sid = ses["session"]["session_id"]

    # Pregunta normativa CDT
    q_cdt = client.post(
        "/api/v1/agent/turn",
        data={"session_id": sid, "transcript_text": "¿Qué dice la norma sobre cerámica soplada y ceja?"},
    )
    assert q_cdt.status_code == 200
    body = q_cdt.json()
    assert body["action"] == "NONE"
    assert body["citations"][0]["rule_id"] == "CDT-CER-01"
    assert body["resume_prompt"]

    # Guardrail seguridad RIDAA-R03 (no presurizar)
    q_ridaa = client.post(
        "/api/v1/agent/turn",
        data={"transcript_text": "¿Qué exige RIDAA para prueba de presión con manómetro?"},
    )
    assert q_ridaa.status_code == 200
    r_body = q_ridaa.json()
    assert any(c["rule_id"] == "RIDAA-R03" for c in r_body["citations"])
    assert r_body["safety_notice"] and "presurizar" in r_body["safety_notice"].lower()

    # Guardrail seguridad RIC-E04 (no abrir tablero)
    q_ric = client.post(
        "/api/v1/agent/turn",
        data={"transcript_text": "¿Se permite tablero eléctrico dentro del baño RIC-E04?"},
    )
    assert q_ric.status_code == 200
    ric_body = q_ric.json()
    assert any(c["rule_id"] == "RIC-E04" for c in ric_body["citations"])
    assert ric_body["safety_notice"] and "tablero" in ric_body["safety_notice"].lower()
    # Citar normativa en borrador (RIC) agrega el aviso del examen normativo de referencia.
    assert ric_body["aviso_normativo"] and "RIC" in ric_body["aviso_normativo"]

    # Hallazgo siempre exige confirmación humana
    q_find = client.post(
        "/api/v1/agent/turn",
        data={"session_id": sid, "transcript_text": "Palmeta soplada en muro ducha, abre hallazgo"},
    )
    assert q_find.status_code == 200
    f_body = q_find.json()
    assert f_body["action"] == "OPEN_FINDING"
    assert f_body["requires_confirmation"] is True


def test_agent_turn_falls_back_cleanly_when_remote_llm_fails(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("AGUILA_INFERENCE_PROVIDER", "legacy")
    monkeypatch.setenv("AGUILA_INFERENCE_URL", "http://127.0.0.1:59999")
    app = create_app(
        AppSettings(
            db_path=tmp_path / "agent_fallback.db",
            evidence_dir=tmp_path / "ev",
            development=True,
            offline_mode=True,
            seed_on_startup=False,
        )
    )
    client = TestClient(app)
    res = client.post(
        "/api/v1/agent/turn",
        data={"transcript_text": "¿Cuál es la tolerancia de cerámica soplada?"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["engine"] == "DETERMINISTIC_FALLBACK"
    assert body["citations"][0]["rule_id"] == "CDT-CER-01"


def test_reconcile_remote_action_promotes_explicit_finding_and_keeps_normative_questions_none() -> None:
    from aguila.backend.agent import _reconcile_remote_action

    assert _reconcile_remote_action(
        "Palmeta soplada en muro ducha, abre hallazgo",
        "NONE",
        {},
    ) == ("OPEN_FINDING", {"note": "Palmeta soplada en muro ducha, abre hallazgo"})

    assert _reconcile_remote_action(
        "¿Qué dice la norma sobre hallazgo de cerámica soplada?",
        "NONE",
        {},
    ) == ("NONE", {})

    assert _reconcile_remote_action(
        "Marca este paso como conforme",
        "NONE",
        {},
    ) == ("MARK_CONFORMANT", {})


def test_sanitize_speech_reply_strips_leaked_action_tags() -> None:
    from aguila.backend.agent import _sanitize_speech_reply

    leaked = (
        "Se observa una palmeta soplada en el muro de ducha, lo cual constituye un hallazgo. "
        "Acción: OPEN_FINDING, nota: Palmeta soplada en muro ducha."
    )
    assert _sanitize_speech_reply(leaked) == (
        "Se observa una palmeta soplada en el muro de ducha, lo cual constituye un hallazgo."
    )

    clean = "La tolerancia para palmetas sopladas o con oquedad es cero."
    assert _sanitize_speech_reply(clean) == clean


def test_agent_guards_negated_finding_close_request_and_normative_action_clamp(
    tmp_path: Path,
) -> None:
    from aguila.backend.agent import _reconcile_remote_action

    assert _reconcile_remote_action("No hay hallazgo", "NONE", {}) == ("NONE", {})
    assert _reconcile_remote_action("No hay hallazgo", "OPEN_FINDING", {"note": "x"}) == ("NONE", {})
    assert _reconcile_remote_action("Cierra el hallazgo", "NONE", {}) == ("NONE", {})
    assert _reconcile_remote_action("Cierra el hallazgo", "OPEN_FINDING", {"note": "x"}) == ("NONE", {})
    assert _reconcile_remote_action(
        "¿Qué dice la norma sobre un enchufe cerca de ducha?",
        "MARK_CONFORMANT",
        {},
    ) == ("NONE", {})

    app = create_app(
        AppSettings(
            db_path=tmp_path / "agent_guards.db",
            evidence_dir=tmp_path / "ev",
            development=True,
            offline_mode=True,
            seed_on_startup=False,
        )
    )
    client = TestClient(app)

    neg = client.post("/api/v1/agent/turn", data={"transcript_text": "No hay hallazgo"})
    assert neg.status_code == 200
    assert neg.json()["action"] == "NONE"
    assert neg.json()["requires_confirmation"] is False

    close = client.post("/api/v1/agent/turn", data={"transcript_text": "Cierra el hallazgo"})
    assert close.status_code == 200
    c_body = close.json()
    assert c_body["action"] == "NONE"
    assert c_body["requires_confirmation"] is False
    assert "encargado" in c_body["speech_reply"].lower()


def test_agent_abstains_on_ambiguous_voice(tmp_path: Path) -> None:
    app = create_app(AppSettings(
        db_path=tmp_path / "ambiguity.db", evidence_dir=tmp_path / "ev",
        development=True, offline_mode=True, seed_on_startup=False,
    ))
    client = TestClient(app)
    for text in ("No conforme", "No hay falla", "No se ve", "¿Se puede cerrar?"):
        response = client.post("/api/v1/agent/turn", data={"transcript_text": text})
        assert response.status_code == 200
        body = response.json()
        assert body["action"] == "NONE"
        assert not body["args"]
        assert not body["requires_confirmation"]
        assert "manualmente" in body["speech_reply"] or "Encargado" in body["speech_reply"]


def test_remote_unsafe_speech_is_replaced(monkeypatch) -> None:
    import asyncio
    from aguila.backend.agent import (
        AgentTurnResponse, ConversationalAgentService, SAFETY_RIDAA_R03,
        SAFETY_RIC_ELECTRICAL, CLOSE_FINDING_GUARD_REPLY, STT_TIMEOUT_S, CHAT_TIMEOUT_S,
    )

    service = ConversationalAgentService(NormativeCatalog.from_migrations_dir(Path("supabase/migrations")),
                                         inference_url="http://unused")
    assert STT_TIMEOUT_S + CHAT_TIMEOUT_S < 16
    for unsafe, expected in (
        ("Presuriza la instalación ahora.", SAFETY_RIDAA_R03),
        ("Abre la caja energizada y revisa los cables.", SAFETY_RIC_ELECTRICAL),
        ("Hallazgo cerrado automáticamente.", CLOSE_FINDING_GUARD_REPLY),
    ):
        async def remote(transcript, state, rules, *_args, **_kwargs):
            return AgentTurnResponse(transcript=transcript, speech_reply=unsafe,
                                     action="MARK_CONFORMANT", args={"note": unsafe}, engine="REMOTE_LLM")
        monkeypatch.setattr(service, "_remote_chat", remote)
        result = asyncio.run(service.handle_turn(transcript_text="Haz una nota breve"))
        assert result.action == "NONE"
        assert result.speech_reply == expected
        assert result.args == {}
        assert result.safety_notice == expected


def test_agent_turn_includes_structured_reasoning_trace_and_latency(
    tmp_path: Path,
) -> None:
    app = create_app(
        AppSettings(
            db_path=tmp_path / "agent_trace.db",
            evidence_dir=tmp_path / "ev",
            development=True,
            offline_mode=True,
            seed_on_startup=False,
        )
    )
    client = TestClient(app)

    res = client.post(
        "/api/v1/agent/turn",
        data={"transcript_text": "¿Qué dice la norma sobre cerámica soplada?"},
    )
    assert res.status_code == 200
    body = res.json()
    steps = body.get("reasoning_steps")
    assert isinstance(steps, list) and len(steps) >= 3
    assert isinstance(body.get("latency_ms"), int) and body["latency_ms"] >= 0
    for s in steps:
        assert s["step"]
        assert s["detail"]
        assert s["status"] in {"ok", "warn", "info"}
    assert any("CDT-CER-01" in s["detail"] for s in steps)
    assert any("guardrail" in s["step"].lower() or "seguridad" in s["detail"].lower() for s in steps)

    close = client.post("/api/v1/agent/turn", data={"transcript_text": "Cierra el hallazgo"})
    assert close.status_code == 200
    close_steps = close.json().get("reasoning_steps") or []
    assert any(
        s["status"] == "warn"
        and "bloqueado" in s["detail"].lower()
        and "encargado" in s["detail"].lower()
        for s in close_steps
    )


def test_agent_turn_propagates_tap_summary_dsp_to_context_and_trace(
    tmp_path: Path, monkeypatch
) -> None:
    import json as json_mod
    import httpx

    captured_payloads = []
    original = httpx.AsyncClient

    def handle(request: httpx.Request) -> httpx.Response:
        captured_payloads.append(json_mod.loads(request.content))
        return httpx.Response(
            200,
            json={
                "message": {
                    "content": json_mod.dumps(
                        {
                            "speech_reply": "Indicio de energía baja compatible con sonido hueco según CDT-CER-01; confirma manualmente.",
                            "action": "NONE",
                        }
                    )
                }
            },
        )

    monkeypatch.setenv("AGUILA_INFERENCE_PROVIDER", "legacy")
    monkeypatch.setenv("AGUILA_INFERENCE_URL", "http://fake-node")
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda *a, **kw: original(transport=httpx.MockTransport(handle)),
    )
    app = create_app(
        AppSettings(
            db_path=tmp_path / "agent_dsp.db",
            evidence_dir=tmp_path / "ev",
            development=True,
            offline_mode=True,
            seed_on_startup=False,
        )
    )
    client = TestClient(app)
    tap_summary = "comparacion=DIFFERENT; distancia=0.34; baja_frec=68%; centroide=740Hz"
    res = client.post(
        "/api/v1/agent/turn",
        data={
            "transcript_text": "Analiza el golpe acústico según CDT-CER-01",
            "tap_comparison": "DIFFERENT",
            "tap_summary": tap_summary,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["engine"] == "REMOTE_LLM"
    assert any("golpe DSP" in s["detail"] for s in body["reasoning_steps"])
    assert len(captured_payloads) == 1
    user_ctx = json_mod.loads(captured_payloads[0]["messages"][1]["content"])
    assert user_ctx["estado_inspeccion"]["tap_summary"] == tap_summary
    assert "tap_summary" in captured_payloads[0]["messages"][0]["content"]
