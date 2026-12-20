"""Prueba la ruta de captura sin enviar imágenes ni credenciales fuera del proceso."""
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from aguila.backend.app import AppSettings, create_app


class PreviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.cfg = AppSettings(development=True, seed_on_startup=False,
                               db_path=root / "test.db", evidence_dir=root / "photos")

    def preview(self, mode="false", replies=None, flat=False):
        image = Image.new("RGB", (320, 240), "gray")
        if not flat:
            draw = ImageDraw.Draw(image)
            for x in range(0, 320, 16):
                draw.rectangle((x, 0, x+7, 239), fill="white")
        buf = io.BytesIO()
        image.save(buf, "JPEG")
        provider = AsyncMock()
        provider.agent_label = lambda role: "Visual"
        provider.configured = True
        provider.complete.side_effect = replies or []
        with patch.dict(os.environ, {"VLM_DRY_RUN": mode}), patch(
            "aguila.backend.app.FoundryClient.from_env", return_value=provider
        ), TestClient(create_app(self.cfg)) as client:
            session = client.post("/api/v1/sessions", json={
                "session_id": "ses_preview_test", "unit_id": "DEPTO-302"
            }).json()
            ctrl = next(c for c in session["controls"] if c["step_code"] == "SELLO_SILICONA_TINA")
            response = client.post(
                f"/api/v1/sessions/ses_preview_test/controls/{ctrl['instance_id']}/photo-review",
                files={"photo": ("capture.jpg", buf.getvalue(), "image/jpeg")},
            )
            self.assertEqual(provider.complete.await_count, len(replies or []))
            return response.json()

    def test_manual(self):
        result = self.preview("true")
        self.assertEqual(result["verdict"], "OFF")
        self.assertFalse(result["aligned"])

    def test_manual_quality(self):
        self.assertEqual(self.preview("true", flat=True)["verdict"], "QUALITY")

    def test_double_read(self):
        result = self.preview(replies=['{"verdict":"MATCH"}', '{"visible":"Sello de silicona junto a tina"}'])
        self.assertTrue(result["aligned"] and result["second_read"])

    def test_timeout(self):
        result = self.preview(replies=[TimeoutError()])
        self.assertEqual(result["verdict"], "UNAVAILABLE")
        self.assertIn("tardó", result["message"])

    def test_mismatch_with_description(self):
        result = self.preview(replies=['{"verdict":"WRONG_OBJECT","detected_subject":"Una taza"}'])
        self.assertEqual(result["verdict"], "WRONG_OBJECT")
        self.assertFalse(result["aligned"])

    def test_bad_second_response(self):
        result = self.preview(replies=['{"verdict":"MATCH"}', 'null'])
        self.assertEqual(result["verdict"], "UNCERTAIN")
        self.assertFalse(result["aligned"])
