"""Invariantes del flujo simplificado del inspector (demo DEPTO-302)."""
from pathlib import Path

import yaml

PROTOCOLS = yaml.safe_load(Path("config/inspection_protocols.yaml").read_text(encoding="utf-8"))
FORBIDDEN = ("tester", "botón de test", "boton de test", "presiona el botón", "disparo físico")


def _steps():
    for room_code, room in PROTOCOLS["rooms"].items():
        for step in room["steps"]:
            yield room_code, step


def test_ningun_paso_pide_pruebas_electricas():
    for room_code, step in _steps():
        prompt = step["voice_prompt"].lower()
        for word in FORBIDDEN:
            assert word not in prompt, f"{room_code}/{step['step_code']} pide «{word}»"


def test_tablero_solo_observar_y_fotografiar():
    step = next(s for _, s in _steps() if s["step_code"] == "DIFERENCIAL_Y_ROTULACION")
    assert step["required_evidence"] == ["PHOTO"]
    assert "no lo abras" in step["voice_prompt"].lower()


def test_golpe_dice_cinco_segundos_como_el_boton():
    for _, step in _steps():
        if "AUDIO_TAP" in step["required_evidence"]:
            assert "tres segundos" not in step["voice_prompt"]
            assert "cinco segundos" in step["voice_prompt"]


def test_ruta_demo_tiene_los_cuatro_recintos():
    assert {"BANO_PRINCIPAL", "COCINA", "TABLERO_ELECTRICO", "DORMITORIO_ESTAR"} <= set(PROTOCOLS["rooms"])
