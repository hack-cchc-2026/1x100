"""Reconocimiento de foto opcional: sugiere elemento, nunca decide ni rompe sin modelo."""

from pathlib import Path

from fastapi.testclient import TestClient

from aguila.backend.app import AppSettings, create_app
from aguila.domain.vision import (
    NO_STATE,
    DisabledDescriber,
    Florence2Describer,
    describer_from_env,
    suggest_from_caption,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
PHOTO = REPO_ROOT / "data" / "demo" / "bano" / "piso_bano_real.jpg"
# Salida real de Florence-2-base (CPU) sobre piso_bano_real.jpg, 19-12-2026.
REAL_CAPTION = (
    "The image shows a bathroom with a tiled floor and a wooden wall, and the walls are made of wood. "
    "The floor is made of porcelain tiles, giving the room a modern and stylish look."
)


class FakeDescriber:
    model_id = "fake-florence"

    def __init__(self, caption):
        self.caption = caption

    def status(self):
        return {"enabled": True, "available": True, "model": self.model_id, "reason": None}

    def describe(self, image_bytes):
        assert image_bytes
        return self.caption


def _client(tmp_path, describer=None):
    settings = AppSettings(
        development=True,
        db_path=tmp_path / "v.db",
        evidence_dir=tmp_path / "evidence",
        protocols_path=REPO_ROOT / "config" / "inspection_protocols.yaml",
        contracts_path=REPO_ROOT / "config" / "subcontractor_contracts.yaml",
        seed_fixture_path=REPO_ROOT / "data" / "fixtures" / "seed_inspections.json",
        offline_mode=True,
        seed_on_startup=False,
    )
    return TestClient(create_app(settings=settings, photo_describer=describer))


def test_caption_real_sugiere_piso_ceramico_sin_inventar_defecto():
    sug = suggest_from_caption(REAL_CAPTION)
    assert sug.element_code == "PISO_CERAMICO"
    assert "CERAMICA_ADHERENCIA" in sug.step_codes
    assert sug.state_hint == NO_STATE


def test_caption_con_fisura_da_pista_de_estado():
    sug = suggest_from_caption("A close-up of a white tiled wall with a cracked tile.")
    assert sug.element_code == "MURO_CERAMICO"
    assert "fisura" in sug.state_hint


def test_caption_sin_elemento_conocido():
    sug = suggest_from_caption("A dog sitting on a couch.")
    assert sug.element_code is None and sug.step_codes == []


def test_apagado_por_defecto(monkeypatch):
    monkeypatch.delenv("AGUILA_VISION_ENABLED", raising=False)
    assert isinstance(describer_from_env(), DisabledDescriber)


def test_sin_modelo_en_disco_no_rompe():
    d = Florence2Describer(model_id=str(REPO_ROOT / "no-existe-modelo"), allow_download=False)
    assert d.describe(PHOTO.read_bytes()) is None
    assert d.status()["available"] is False


def test_endpoint_apagado_responde_no_disponible(tmp_path, monkeypatch):
    monkeypatch.delenv("AGUILA_VISION_ENABLED", raising=False)
    c = _client(tmp_path)
    assert c.get("/api/v1/vision/status").json()["enabled"] is False
    r = c.post("/api/v1/vision/suggest", files={"photo": ("p.jpg", PHOTO.read_bytes(), "image/jpeg")})
    assert r.status_code == 200
    body = r.json()
    assert body["available"] is False
    assert body["requires_inspector_confirmation"] is True and body["closes_findings"] is False


def test_endpoint_sugiere_controles_del_recinto(tmp_path):
    c = _client(tmp_path, FakeDescriber(REAL_CAPTION))
    r = c.post(
        "/api/v1/vision/suggest",
        data={"room_code": "BANO_PRINCIPAL", "step_code": "CERAMICA_ADHERENCIA"},
        files={"photo": ("p.jpg", PHOTO.read_bytes(), "image/jpeg")},
    )
    body = r.json()
    assert body["available"] is True
    assert body["element_label"] == "piso de cerámica o porcelanato"
    assert body["matches_current_step"] is True
    assert [s["step_code"] for s in body["candidate_steps"]] == ["CERAMICA_ADHERENCIA"]
    assert body["closes_findings"] is False
