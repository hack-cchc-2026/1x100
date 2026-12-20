"""Pruebas de análisis acústico FFT, calidad fotográfica y bóveda segura."""

from __future__ import annotations

import io
import wave
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from aguila.domain.acoustic import analyze_ceramic_tap_wav
from aguila.domain.evidence import EvidenceVault, evaluate_photo_quality


def _synth_wav_pcm16(freq_hz: float | None, duration_s: float = 0.6, sr: int = 16000) -> bytes:
    """Genera un WAV PCM 16-bit sintético de prueba."""
    n = int(duration_s * sr)
    t = np.arange(n) / sr
    if freq_hz is None:
        samples = np.zeros(n, dtype=np.int16)
    else:
        envelope = np.exp(-3.0 * t)
        signal = 12000.0 * envelope * np.sin(2.0 * np.pi * freq_hz * t)
        samples = np.clip(signal, -32767, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(samples.tobytes())
    return buf.getvalue()


def _make_sharp_image_bytes() -> bytes:
    img = Image.new("RGB", (320, 240), (140, 140, 140))
    draw = ImageDraw.Draw(img)
    for x in range(0, 320, 16):
        for y in range(0, 240, 16):
            color = (30, 30, 30) if ((x + y) // 16) % 2 == 0 else (230, 230, 230)
            draw.rectangle([x, y, x + 16, y + 16], fill=color)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_flat_blurry_image_bytes() -> bytes:
    img = Image.new("RGB", (320, 240), (120, 120, 120))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return buf.getvalue()


def test_acoustic_tap_classification() -> None:
    """Distingue tono hueco (~450 Hz), macizo (~2400 Hz) y silencio."""
    hollow = analyze_ceramic_tap_wav(_synth_wav_pcm16(450.0))
    assert hollow.classification == "HOLLOW_SUSPECTED"
    assert hollow.low_band_ratio >= 0.58

    solid = analyze_ceramic_tap_wav(_synth_wav_pcm16(2400.0))
    assert solid.classification == "SOLID_LIKELY"
    assert solid.spectral_centroid_hz >= 1300.0

    silence = analyze_ceramic_tap_wav(_synth_wav_pcm16(None))
    assert silence.classification == "INCONCLUSIVE_NOISE"


def test_photo_quality_and_evidence_vault(tmp_path: Path) -> None:
    """Verifica detección de foto nítida vs borrosa, compresión <150 KB y path traversal."""
    sharp_bytes = _make_sharp_image_bytes()
    flat_bytes = _make_flat_blurry_image_bytes()

    sharp_q = evaluate_photo_quality(sharp_bytes)
    assert sharp_q.is_acceptable

    flat_q = evaluate_photo_quality(flat_bytes)
    assert not flat_q.is_acceptable
    assert flat_q.issues

    vault = EvidenceVault(tmp_path / "evidence", max_bytes=153_600)
    saved = vault.save_jpeg("obs_test_before", sharp_bytes)
    assert saved.path.exists()
    assert saved.size_bytes < 153_600

    with pytest.raises(ValueError):
        vault.resolve_safe_path("../outside")
