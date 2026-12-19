"""Comprueba visión con el nodo configurado, sin fotos de obra ni sesiones persistentes."""
from __future__ import annotations

import io
import os
import random
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aguila.backend.app import AppSettings, create_app  # noqa: E402


def sample(rgb: tuple[int, int, int]) -> bytes:
    """Cuadrado de color sobre un patrón de enfoque en blanco y negro."""
    im = Image.new("RGB", (640, 480), "white")
    draw = ImageDraw.Draw(im)
    for x in range(0, 640, 16):
        for y in range(0, 480, 16):
            if (x + y) % 32 == 0:
                draw.rectangle((x, y, x + 15, y + 15), fill="black")
    draw.rectangle((145, 65, 495, 415), fill=rgb)
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def main() -> None:
    if os.getenv("VLM_DRY_RUN", "true").lower() != "false" or not (
        os.getenv("AGUILA_INFERENCE_URL") and os.getenv("AGUILA_VLM_MODEL")
    ):
        raise SystemExit("Configura AGUILA_INFERENCE_URL, AGUILA_VLM_MODEL y VLM_DRY_RUN=false.")
    if Path.cwd().resolve() != ROOT:
        raise SystemExit("Ejecuta la prueba desde la raíz del repositorio.")
    colors = {"rojo": (220, 15, 15), "azul": (15, 40, 225), "verde": (0, 180, 20)}
    with TemporaryDirectory() as temp:
        cfg = AppSettings(development=True, db_path=Path(temp) / "test.db",
                          evidence_dir=Path(temp) / "ev", seed_on_startup=False)
        with TestClient(create_app(cfg)) as client:
            response = client.post("/api/v1/sessions", json={
                "session_id": "ses_synthetic", "unit_id": "DEPTO-302", "room_codes": ["BANO_PRINCIPAL"]
            })
            response.raise_for_status()
            control = next(c for c in response.json()["controls"] if c["step_code"] == "SELLO_SILICONA_TINA")
            for expected in random.sample(list(colors), len(colors)):
                result = client.post("/api/v1/agent/turn", data={
                    "session_id": "ses_synthetic", "instance_id": control["instance_id"],
                    "transcript_text": "Prueba de visión. ¿De qué color es el cuadrado central? Responde solo el color.",
                }, files={"photo": ("test.jpg", sample(colors[expected]), "image/jpeg")})
                result.raise_for_status()
                answer = result.json()
                text = answer["speech_reply"].lower()
                matches = set(re.findall(r"\b(rojo|azul|verde)\b", text))
                if (answer["engine"] != "REMOTE_LLM" or not answer["image_model"]
                        or answer["action"] != "NONE" or matches != {expected}):
                    raise SystemExit(f"Visión sin verificar. Se esperaba {expected}. Respuesta: {text}")
                print(f"{expected} OK · {answer['image_model']} · {answer['latency_ms']} ms")


if __name__ == "__main__":
    main()
