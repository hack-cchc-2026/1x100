"""Entrecruce normativo: sugerencias cumple / no cumple / requiere revisión por paso."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from aguila.domain.loaders import load_inspection_protocols
from aguila.domain.normativa_catalog import AVISO_EXAMEN_NORMATIVO, NormativeCatalog
from aguila.domain.normative_checks import (
    evaluate_step,
    load_normative_checks,
    missing_rules,
    parse_rule_inputs,
)
from tests.test_r3_guided_inspection import _make_app, _sharp_jpeg

REPO_ROOT = Path(__file__).resolve().parents[1]
CATALOG = NormativeCatalog.from_migrations_dir(REPO_ROOT / "supabase" / "migrations")
CONFIG = load_normative_checks(REPO_ROOT / "config" / "normative_checks.yaml").value


def _by_rule(results: list[dict]) -> dict[str, dict]:
    return {r["rule_id"]: r for r in results}


def test_config_valid_and_every_rule_exists_in_catalog() -> None:
    assert CONFIG is not None
    assert missing_rules(CONFIG, CATALOG) == []


def test_every_mapped_step_exists_in_protocols() -> None:
    proto = load_inspection_protocols(REPO_ROOT / "config" / "inspection_protocols.yaml").value
    steps = {s.step_code for room in proto.rooms.values() for s in room.steps}
    assert set(CONFIG.steps) <= steps
    # Cada control del protocolo (incluido Baño accesible) tiene reglas que contrastar.
    assert steps <= set(CONFIG.steps)


def test_measured_rule_cumple_no_cumple_and_missing() -> None:
    ok = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-H01": {"valores": {"altura_piso_cielo_m": 2.35}}}
    )))
    assert ok["OGUC-H01"]["outcome"] == "CUMPLE"
    assert ok["OGUC-H01"]["is_suggestion"] is True

    low = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-H01": {"valores": {"altura_piso_cielo_m": 2.25}}}
    )))
    assert low["OGUC-H01"]["outcome"] == "NO_CUMPLE"
    assert "mínimo 2,3 m" in low["OGUC-H01"]["motivo"]

    # Límite exacto cumple (sin errores de coma flotante).
    edge = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-H01": {"valores": {"altura_piso_cielo_m": 2.3}}}
    )))
    assert edge["OGUC-H01"]["outcome"] == "CUMPLE"

    empty = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", {}))
    assert empty["OGUC-H01"]["outcome"] == "REQUIERE_REVISION"
    assert empty["OGUC-H01"]["motivo"].startswith("Falta medir")


def test_non_measurement_methods_never_auto_cumple() -> None:
    # CDT-PIN-01 es visual: medidas dentro del límite quedan en revisión, fuera del límite no cumple.
    inside = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"CDT-PIN-01": {"valores": {"defecto_espesor_mm": 0.5, "defecto_largo_mm": 3}}}
    )))
    assert inside["CDT-PIN-01"]["outcome"] == "REQUIERE_REVISION"
    outside = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"CDT-PIN-01": {"valores": {"defecto_largo_mm": 8}}}
    )))
    assert outside["CDT-PIN-01"]["outcome"] == "NO_CUMPLE"

    # RIC-E03 es documental: 30 mA no basta para "cumple"; 100 mA sí sugiere no cumple.
    rated = _by_rule(evaluate_step(CONFIG, CATALOG, "DIFERENCIAL_Y_ROTULACION", parse_rule_inputs(
        {"RIC-E03": {"valores": {"sensibilidad_ma": 30}}}
    )))
    assert rated["RIC-E03"]["outcome"] == "REQUIERE_REVISION"
    assert "documental" in rated["RIC-E03"]["motivo"].lower()
    bad = _by_rule(evaluate_step(CONFIG, CATALOG, "DIFERENCIAL_Y_ROTULACION", parse_rule_inputs(
        {"RIC-E03": {"valores": {"sensibilidad_ma": 100}}}
    )))
    assert bad["RIC-E03"]["outcome"] == "NO_CUMPLE"


def test_target_without_tolerance_goes_to_review_not_fail() -> None:
    res = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-S15": {"valores": {"altura_mecanismo_m": 1.0}}}
    )))
    assert res["OGUC-S15"]["outcome"] == "REQUIERE_REVISION"
    assert "sin tolerancia publicada" in res["OGUC-S15"]["motivo"]
    exact = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-S15": {"valores": {"altura_mecanismo_m": 0.95}}}
    )))
    assert exact["OGUC-S15"]["outcome"] == "CUMPLE"


def test_not_applicable_and_invalid_inputs() -> None:
    res = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-S13": {"aplica": False, "valores": {"ancho_hoja_m": 0.5}}}
    )))
    assert res["OGUC-S13"]["outcome"] == "NO_APLICA"
    with pytest.raises(ValueError):
        parse_rule_inputs("{no es json")
    with pytest.raises(ValueError):
        parse_rule_inputs({"OGUC-H01": {"valores": {"altura_piso_cielo_m": -1}}})
    with pytest.raises(ValueError):
        evaluate_step(CONFIG, CATALOG, "SELLO_SILICONA_TINA", parse_rule_inputs({"OGUC-H01": {}}))
    with pytest.raises(ValueError):
        evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
            {"OGUC-H01": {"valores": {"otra_cosa": 1}}}
        ))


def test_api_end_to_end_exam_in_finding_report_inbox_and_human_review(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    sharp = _sharp_jpeg()
    with TestClient(app) as client:
        proto = client.get("/api/v1/protocols").json()
        assert proto["normative_exam"]["notice"] == AVISO_EXAMEN_NORMATIVO
        assert [c["rule_id"] for c in proto["normative_checks"]["PENDIENTE_DESAGUE"]] == [
            "RIDAA-R09",
            "RIDAA-R10",
        ]

        s = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_norm", "unit_id": "DEPTO-501", "room_codes": ["DORMITORIO_ESTAR"]},
        ).json()
        ctrl = s["controls"][0]
        url = f"/api/v1/sessions/ses_norm/controls/{ctrl['instance_id']}/evaluate"

        bad = client.post(url, data={"op_id": "op_n0", "outcome": "OBSERVED", "normative_inputs": "{x"})
        assert bad.status_code == 422

        inputs = json.dumps({
            "OGUC-H01": {"valores": {"altura_piso_cielo_m": 2.2}},
            "OGUC-S13": {"aplica": False},
        })
        r = client.post(
            url,
            data={"op_id": "op_n1", "outcome": "OBSERVED", "inspector_text": "Cielo bajo.",
                  "normative_inputs": inputs},
            files={"photo": ("p.jpg", sharp, "image/jpeg")},
        )
        assert r.status_code == 201, r.text
        body = r.json()
        checks = _by_rule(body["normative_checks"])
        assert checks["OGUC-H01"]["outcome"] == "NO_CUMPLE"
        assert checks["OGUC-S13"]["outcome"] == "NO_APLICA"
        assert body["normative_exam"]["notice"] == AVISO_EXAMEN_NORMATIVO
        assert _by_rule(body["observation"]["normative_checks"])["OGUC-H01"]["outcome"] == "NO_CUMPLE"
        assert _by_rule(body["control"]["normative_checks"])["OGUC-H01"]["outcome"] == "NO_CUMPLE"

        # Mismo op_id con otras medidas es conflicto de idempotencia.
        other = json.dumps({"OGUC-H01": {"valores": {"altura_piso_cielo_m": 2.4}}})
        conflict = client.post(
            url,
            data={"op_id": "op_n1", "outcome": "OBSERVED", "inspector_text": "Cielo bajo.",
                  "normative_inputs": other},
            files={"photo": ("p.jpg", sharp, "image/jpeg")},
        )
        assert conflict.status_code == 409

        rep = client.post("/api/v1/sessions/ses_norm/reports", json={}).json()
        assert rep["normative_notice"] == AVISO_EXAMEN_NORMATIVO
        assert rep["normative_summary"]["NO_CUMPLE"] == 1
        assert rep["normative_exam"][0]["step_code"] == "PUERTAS_VENTANAS_Y_PINTURA"
        assert rep["findings"][0]["normative_checks"]

        inbox = client.get("/api/v1/manager/inbox").json()
        assert inbox["normative_pending_count"] == 1
        obs_id = body["observation"]["observation_id"]

        denied = client.post(
            f"/api/v1/observations/{obs_id}/normative-review",
            json={"decision": "CONFIRMA", "actor_id": "x", "actor_role": "INSPECTOR", "rationale": "x"},
        )
        assert denied.status_code == 403
        ok = client.post(
            f"/api/v1/observations/{obs_id}/normative-review",
            json={"decision": "CONFIRMA", "actor_id": "Rodrigo", "actor_role": "SITE_MANAGER",
                  "rationale": "Medí de nuevo: 2,21 m."},
        )
        assert ok.status_code == 200
        assert ok.json()["observation"]["normative_review"]["decision"] == "CONFIRMA"
        # La revisión normativa no cierra el hallazgo.
        assert ok.json()["observation"]["review_status"] == "PENDING_REVIEW"
        assert client.get("/api/v1/manager/inbox").json()["normative_pending_count"] == 0


def test_not_applicable_control_clears_exam(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        s = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_na", "unit_id": "DEPTO-502", "room_codes": ["TABLERO_ELECTRICO"]},
        ).json()
        ctrl = s["controls"][0]
        r = client.post(
            f"/api/v1/sessions/ses_na/controls/{ctrl['instance_id']}/evaluate",
            data={"op_id": "op_na1", "outcome": "NOT_APPLICABLE", "reason": "Sin tablero en la unidad."},
        )
        assert r.status_code == 201
        assert r.json()["normative_checks"] == []


def test_bano_accesible_a21_bars_range_and_visual_part() -> None:
    # Barras dentro de norma: queda en revisión por la superficie antideslizante (parte visual).
    good = _by_rule(evaluate_step(CONFIG, CATALOG, "BANO_ACCESIBLE", parse_rule_inputs({
        "OGUC-A21": {"valores": {"diametro_barra_cm": 4.0, "largo_barra_m": 0.7, "altura_barra_m": 0.75}},
    })))
    assert good["OGUC-A21"]["outcome"] == "REQUIERE_REVISION"
    assert "antideslizante" in good["OGUC-A21"]["motivo"]
    # Diámetro sin máximo (A21 rev. 2): 6 cm no se castiga; 3 cm sí.
    thick = _by_rule(evaluate_step(CONFIG, CATALOG, "BANO_ACCESIBLE", parse_rule_inputs({
        "OGUC-A21": {"valores": {"diametro_barra_cm": 6.0}},
    })))
    assert thick["OGUC-A21"]["outcome"] == "REQUIERE_REVISION"
    thin = _by_rule(evaluate_step(CONFIG, CATALOG, "BANO_ACCESIBLE", parse_rule_inputs({
        "OGUC-A21": {"valores": {"diametro_barra_cm": 3.0, "largo_barra_m": 0.7, "altura_barra_m": 0.75}},
    })))
    assert thin["OGUC-A21"]["outcome"] == "NO_CUMPLE"
    assert "mínimo 3,5 cm" in thin["OGUC-A21"]["motivo"]

    # A27 es un rango 0,40–0,80 m.
    for value, expected in ((0.4, "CUMPLE"), (0.8, "CUMPLE"), (0.85, "NO_CUMPLE"), (0.3, "NO_CUMPLE")):
        res = _by_rule(evaluate_step(CONFIG, CATALOG, "BANO_ACCESIBLE", parse_rule_inputs({
            "OGUC-A27": {"valores": {"altura_accesorio_inodoro_m": value}},
        })))
        assert res["OGUC-A27"]["outcome"] == expected, value


ZONA_HUMEDA = "ELECTRICIDAD_ZONA_HUMEDA"


def test_zona_humeda_es_control_del_bano_con_reglas_ric() -> None:
    proto = load_inspection_protocols(REPO_ROOT / "config" / "inspection_protocols.yaml").value
    step = next(s for s in proto.rooms["BANO_PRINCIPAL"].steps if s.step_code == ZONA_HUMEDA)
    assert step.title.startswith("Interruptores y luminarias en zona húmeda")
    assert [c.rule_id for c in CONFIG.steps[ZONA_HUMEDA]] == ["RIC-E01", "RIC-E02", "RIC-L17"]
    # Opcional: el mismo texto invita a marcar No aplica.
    assert "No aplica" in step.voice_prompt


def test_textos_electricos_no_instruyen_manipular_la_instalacion() -> None:
    proto = load_inspection_protocols(REPO_ROOT / "config" / "inspection_protocols.yaml").value
    step = next(s for s in proto.rooms["BANO_PRINCIPAL"].steps if s.step_code == ZONA_HUMEDA)
    textos = [step.voice_prompt, *(c.guia for c in CONFIG.steps[ZONA_HUMEDA])]
    prohibido = ("abre ", "abrir la", "desmonta la", "toca el", "toca los", "tester", "presiona", "mide la tensión")
    for texto in textos:
        bajo = texto.lower()
        assert not any(p in bajo for p in prohibido), texto
    assert "no toques cables" in step.voice_prompt.lower()
    assert "pruebas eléctricas" in step.voice_prompt.lower()


def test_zona_humeda_nunca_sugiere_cumple() -> None:
    # Sin datos: las tres reglas (mixtas o documental) quedan en revisión.
    res = _by_rule(evaluate_step(CONFIG, CATALOG, ZONA_HUMEDA, {}))
    assert set(res) == {"RIC-E01", "RIC-E02", "RIC-L17"}
    assert {r["outcome"] for r in res.values()} == {"REQUIERE_REVISION"}
    assert all(r["is_suggestion"] and r["is_draft"] for r in res.values())
    assert "documental" in res["RIC-E02"]["motivo"].lower()
    assert "mixta" in res["RIC-L17"]["motivo"].lower()
    # Aplicabilidad mixta: lo marcado como no aplica sale, el resto sigue en revisión.
    mixed = _by_rule(evaluate_step(CONFIG, CATALOG, ZONA_HUMEDA, parse_rule_inputs({
        "RIC-E01": {"aplica": False},
        "RIC-L17": {"aplica": True},
    })))
    assert mixed["RIC-E01"]["outcome"] == "NO_APLICA"
    assert mixed["RIC-E02"]["outcome"] == "REQUIERE_REVISION"
    assert mixed["RIC-L17"]["outcome"] == "REQUIERE_REVISION"
    # No hay medidas que el inspector pueda ingresar.
    with pytest.raises(ValueError):
        evaluate_step(CONFIG, CATALOG, ZONA_HUMEDA, parse_rule_inputs({
            "RIC-L17": {"valores": {"ip": 44}},
        }))


def test_zona_humeda_marcable_no_aplica_en_visita(tmp_path: Path) -> None:
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        s = client.post(
            "/api/v1/sessions",
            json={"session_id": "ses_zh", "unit_id": "DEPTO-303", "room_codes": ["BANO_PRINCIPAL"]},
        ).json()
        ctrl = next(c for c in s["controls"] if c["step_code"] == ZONA_HUMEDA)
        r = client.post(
            f"/api/v1/sessions/ses_zh/controls/{ctrl['instance_id']}/evaluate",
            data={"op_id": "op_zh_na", "outcome": "NOT_APPLICABLE",
                  "reason": "Sin interruptores ni luminarias cerca de tina o lavamanos."},
        )
        assert r.status_code == 201
        assert r.json()["normative_checks"] == []
        assert r.json()["metrics"]["not_applicable_na"] == 1


def _measure(results: list[dict], rule_id: str, key: str) -> dict:
    return next(m for m in _by_rule(results)[rule_id]["measures"] if m["key"] == key)


def test_tramos_minimo_tres_tramos_sin_cifra() -> None:
    def run(tramo: str) -> dict:
        return _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
            {"OGUC-H01": {"tramos": {"altura_piso_cielo_m": tramo}}}
        )))["OGUC-H01"]

    assert run("sobre")["outcome"] == "CUMPLE"
    assert run("bajo")["outcome"] == "NO_CUMPLE"
    medio = run("medio")
    # En el límite es dudoso: nunca se convierte en cumple.
    assert medio["outcome"] == "REQUIERE_REVISION"
    assert medio["measures"][0]["ok"] is None
    assert medio["measures"][0]["value"] is None
    assert medio["measures"][0]["tramo"] == "medio"
    assert "2,29 y 2,31" in medio["motivo"]


def test_tramos_maximo_y_rango() -> None:
    res = evaluate_step(CONFIG, CATALOG, "CERAMICA_ADHERENCIA", parse_rule_inputs(
        {"CDT-CER-01": {"tramos": {"ceja_mm": "bajo"}}}
    ))
    assert _measure(res, "CDT-CER-01", "ceja_mm")["ok"] is True
    res = evaluate_step(CONFIG, CATALOG, "CERAMICA_ADHERENCIA", parse_rule_inputs(
        {"CDT-CER-01": {"tramos": {"ceja_mm": "sobre"}}}
    ))
    assert _by_rule(res)["CDT-CER-01"]["outcome"] == "NO_CUMPLE"
    rango = evaluate_step(CONFIG, CATALOG, "BANO_ACCESIBLE", parse_rule_inputs(
        {"OGUC-A27": {"tramos": {"altura_accesorio_inodoro_m": "medio"}}}
    ))
    assert _measure(rango, "OGUC-A27", "altura_accesorio_inodoro_m")["ok"] is True


def test_tramos_valor_fijo_si_no_y_margen_cero() -> None:
    si = evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-S15": {"tramos": {"altura_mecanismo_m": "si"}}}
    ))
    assert _measure(si, "OGUC-S15", "altura_mecanismo_m")["ok"] is True
    no = evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-S15": {"tramos": {"altura_mecanismo_m": "no"}}}
    ))
    assert _measure(no, "OGUC-S15", "altura_mecanismo_m")["ok"] is None
    # La sensibilidad se lee en la etiqueta: dos tramos, sin tramo en el límite.
    ok = evaluate_step(CONFIG, CATALOG, "DIFERENCIAL_Y_ROTULACION", parse_rule_inputs(
        {"RIC-E03": {"tramos": {"sensibilidad_ma": "bajo"}}}
    ))
    m = _measure(ok, "RIC-E03", "sensibilidad_ma")
    assert m["ok"] is True and m["margen"] == 0
    with pytest.raises(ValueError):
        evaluate_step(CONFIG, CATALOG, "DIFERENCIAL_Y_ROTULACION", parse_rule_inputs(
            {"RIC-E03": {"tramos": {"sensibilidad_ma": "medio"}}}
        ))


def test_tramos_invalidos_y_cifra_manda() -> None:
    with pytest.raises(ValueError):
        evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
            {"OGUC-S15": {"tramos": {"altura_mecanismo_m": "sobre"}}}
        ))
    with pytest.raises(ValueError):
        parse_rule_inputs({"OGUC-H01": {"tramos": {"altura_piso_cielo_m": "quizas"}}})
    res = evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"OGUC-H01": {"valores": {"altura_piso_cielo_m": 2.2}, "tramos": {"altura_piso_cielo_m": "sobre"}}}
    ))
    assert _by_rule(res)["OGUC-H01"]["outcome"] == "NO_CUMPLE"


def test_visto_cumple_cierra_reglas_visuales_y_mixtas() -> None:
    # Visual sin medidas: el sello de la tina pasa a "cumple" verificado por el inspector.
    sello = _by_rule(evaluate_step(CONFIG, CATALOG, "SELLO_SILICONA_TINA", parse_rule_inputs(
        {"CDT-SEL-01": {"visto_cumple": True}}
    )))["CDT-SEL-01"]
    assert sello["outcome"] == "CUMPLE"
    assert sello["visto_cumple"] is True
    assert sello["is_suggestion"] is True
    assert "visto, cumple" in sello["motivo"].lower()

    # Visual con medidas: visto no tapa una medida fuera del límite ni una que falta.
    pin_fail = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"CDT-PIN-01": {"visto_cumple": True, "valores": {"defecto_largo_mm": 8, "defecto_espesor_mm": 0.5}}}
    )))["CDT-PIN-01"]
    assert pin_fail["outcome"] == "NO_CUMPLE"
    assert pin_fail["visto_cumple"] is True
    pin_open = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"CDT-PIN-01": {"visto_cumple": True, "valores": {"defecto_largo_mm": 3}}}
    )))["CDT-PIN-01"]
    assert pin_open["outcome"] == "REQUIERE_REVISION"
    assert pin_open["motivo"].startswith("Falta medir")
    pin_ok = _by_rule(evaluate_step(CONFIG, CATALOG, "PUERTAS_VENTANAS_Y_PINTURA", parse_rule_inputs(
        {"CDT-PIN-01": {"visto_cumple": True, "valores": {"defecto_largo_mm": 3, "defecto_espesor_mm": 0.5}}}
    )))["CDT-PIN-01"]
    assert pin_ok["outcome"] == "CUMPLE"

    # Medición con parte visual (A21): con las medidas dentro, visto la cierra.
    a21 = {"valores": {"diametro_barra_cm": 3.5, "largo_barra_m": 0.7, "altura_barra_m": 0.75}}
    sin_visto = _by_rule(evaluate_step(CONFIG, CATALOG, "BANO_ACCESIBLE", parse_rule_inputs({"OGUC-A21": a21})))
    assert sin_visto["OGUC-A21"]["outcome"] == "REQUIERE_REVISION"
    con_visto = _by_rule(evaluate_step(CONFIG, CATALOG, "BANO_ACCESIBLE", parse_rule_inputs(
        {"OGUC-A21": {**a21, "visto_cumple": True}}
    )))
    assert con_visto["OGUC-A21"]["outcome"] == "CUMPLE"

    # No aplica manda sobre visto.
    na = _by_rule(evaluate_step(CONFIG, CATALOG, "SELLO_SILICONA_TINA", parse_rule_inputs(
        {"CDT-SEL-01": {"aplica": False, "visto_cumple": True}}
    )))["CDT-SEL-01"]
    assert na["outcome"] == "NO_APLICA"
    assert na["visto_cumple"] is False


def test_visto_cumple_no_admitido_en_documentales_medicion_pura_ni_electricas_de_instalador() -> None:
    for step, rule in (
        ("DIFERENCIAL_Y_ROTULACION", "RIC-E03"),  # documental
        ("ELECTRICIDAD_ZONA_HUMEDA", "RIC-E02"),  # documental
        ("ELECTRICIDAD_ZONA_HUMEDA", "RIC-E01"),  # mixta, la confirma un instalador autorizado
        ("ELECTRICIDAD_ZONA_HUMEDA", "RIC-L17"),
        ("PUERTAS_VENTANAS_Y_PINTURA", "OGUC-H01"),  # medición sin parte visual
    ):
        with pytest.raises(ValueError, match="visto, cumple"):
            evaluate_step(CONFIG, CATALOG, step, parse_rule_inputs({rule: {"visto_cumple": True}}))
    # El catálogo que ve la PWA indica qué reglas lo admiten.
    from aguila.domain.normative_checks import step_check_catalog

    cat = step_check_catalog(CONFIG, CATALOG)
    flags = {(s, r["rule_id"]): r["admite_visto_cumple"] for s, rules in cat.items() for r in rules}
    assert flags[("SELLO_SILICONA_TINA", "CDT-SEL-01")] is True
    assert flags[("DIFERENCIAL_Y_ROTULACION", "RIC-E04")] is True
    assert flags[("BANO_ACCESIBLE", "OGUC-A21")] is True
    assert flags[("DIFERENCIAL_Y_ROTULACION", "RIC-E03")] is False
    assert flags[("ELECTRICIDAD_ZONA_HUMEDA", "RIC-E01")] is False
    assert flags[("PUERTAS_VENTANAS_Y_PINTURA", "OGUC-H01")] is False
