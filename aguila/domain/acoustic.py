"""Análisis acústico FFT (DSP liviano) para detección orientativa de cerámica hueca."""

from __future__ import annotations

import io
import wave

import numpy as np

from aguila.domain.models import AcousticTapResult

MIN_RMS_ENERGY = 250.0

# Distancia aproximada del celular a la cerámica, en una medida que el inspector
# puede comprobar sin huincha: un palmo (mano abierta, del pulgar al meñique).
TAP_DISTANCE_HINT = "Pon el celular a un palmo de la cerámica (mano abierta, del pulgar al meñique)."

# Textos del golpe para el informe. Comparan con una referencia; no diagnostican.
TAP_COMPARISON_TEXT = {
    "SIMILAR": "Suena similar a la cerámica de referencia.",
    "DIFFERENT": "Suena distinto a la cerámica de referencia. Conviene revisar.",
    "NO_REFERENCE": "Golpe grabado sin cerámica de referencia: no se comparó.",
}
TAP_DECISION_TEXT = {
    "ACCEPTED": "El inspector está de acuerdo con la sugerencia.",
    "REJECTED": "El inspector no está de acuerdo con la sugerencia.",
    None: "El inspector no revisó la sugerencia.",
}
TAP_REPORT_NOTICE = (
    "El golpe compara el sonido de cada cerámica con una cerámica de referencia que el "
    "inspector sabe firme. Es una sugerencia: no confirma ni descarta una falla de instalación."
)


def build_tap_check(
    comparison: str,
    decision: str | None,
    reference_id: str | None,
    audio_url: str,
    recorded_at: str,
) -> dict[str, object]:
    """Resultado del golpe tal como queda en el control y en el informe."""
    return {
        "comparison": comparison,
        "comparison_text": TAP_COMPARISON_TEXT[comparison],
        "inspector_decision": decision,
        "decision_text": TAP_DECISION_TEXT[decision] if comparison != "NO_REFERENCE" else "",
        "reference_id": reference_id or None,
        "audio_url": audio_url,
        "recorded_at": recorded_at,
    }
CLIPPING_SAMPLE_THRESHOLD = 32700
CLIPPING_RATIO_LIMIT = 0.01


def analyze_ceramic_tap_wav(wav_bytes: bytes) -> AcousticTapResult:
    """Analiza un audio WAV PCM 16-bit del golpe en cerámica mediante FFT.

    Incluye validación de saturación/clipping y silencio. El resultado es un
    indicio técnico sujeto siempre a confirmación del inspector.
    """
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        sample_width = wf.getsampwidth()
        channels = wf.getnchannels()
        sample_rate = wf.getframerate()
        n_frames = wf.getnframes()
        raw_frames = wf.readframes(n_frames)

    if sample_width != 2:
        raise ValueError("Solo se admite WAV PCM de 16 bits.")
    if sample_rate <= 0 or n_frames == 0:
        raise ValueError("El archivo WAV no contiene muestras válidas.")

    samples = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float64)
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1)

    duration_s = float(len(samples) / sample_rate)
    rms_energy = float(np.sqrt(np.mean(samples**2)))
    clipped_ratio = float(np.mean(np.abs(samples) >= CLIPPING_SAMPLE_THRESHOLD))
    clipping_detected = clipped_ratio > CLIPPING_RATIO_LIMIT

    if clipping_detected:
        return AcousticTapResult(
            classification="INCONCLUSIVE_NOISE",
            low_band_ratio=0.0,
            spectral_centroid_hz=0.0,
            rms_energy=round(rms_energy, 2),
            duration_s=round(duration_s, 3),
            sample_rate_hz=sample_rate,
            confidence=0.2,
            clipping_detected=True,
            guidance_message=(
                "Audio saturado: el golpe sonó demasiado fuerte para el micrófono. "
                "Aleja el celular a dos palmos de la cerámica y vuelve a grabar 5 segundos."
            ),
        )

    if rms_energy < MIN_RMS_ENERGY:
        return AcousticTapResult(
            classification="INCONCLUSIVE_NOISE",
            low_band_ratio=0.0,
            spectral_centroid_hz=0.0,
            rms_energy=round(rms_energy, 2),
            duration_s=round(duration_s, 3),
            sample_rate_hz=sample_rate,
            confidence=0.2,
            clipping_detected=False,
            guidance_message=(
                "Señal insuficiente o silencio detectado. Pon el celular a un palmo de la "
                "cerámica, golpea con firmeza y vuelve a grabar 5 segundos."
            ),
        )

    windowed = samples * np.hanning(len(samples))
    spectrum = np.abs(np.fft.rfft(windowed))
    freqs = np.fft.rfftfreq(len(windowed), d=1.0 / sample_rate)

    band_mask = (freqs >= 200.0) & (freqs <= 4000.0)
    low_mask = (freqs >= 200.0) & (freqs <= 900.0)

    total_power = float(np.sum(spectrum[band_mask] ** 2))
    low_power = float(np.sum(spectrum[low_mask] ** 2))

    if total_power <= 1e-12:
        return AcousticTapResult(
            classification="INCONCLUSIVE_NOISE",
            low_band_ratio=0.0,
            spectral_centroid_hz=0.0,
            rms_energy=round(rms_energy, 2),
            duration_s=round(duration_s, 3),
            sample_rate_hz=sample_rate,
            confidence=0.25,
            clipping_detected=False,
            guidance_message="No se detectó energía útil en banda 200-4000 Hz. Repite el golpe.",
        )

    low_band_ratio = float(min(1.0, max(0.0, low_power / total_power)))
    band_mag = spectrum[band_mask]
    band_freqs = freqs[band_mask]
    centroid_hz = float(np.sum(band_freqs * band_mag) / (np.sum(band_mag) + 1e-12))

    if low_band_ratio >= 0.58 and centroid_hz < 1100.0:
        confidence = min(0.95, round(0.65 + (low_band_ratio - 0.58) * 0.7, 2))
        return AcousticTapResult(
            classification="HOLLOW_SUSPECTED",
            low_band_ratio=round(low_band_ratio, 3),
            spectral_centroid_hz=round(centroid_hz, 1),
            rms_energy=round(rms_energy, 2),
            duration_s=round(duration_s, 3),
            sample_rate_hz=sample_rate,
            confidence=confidence,
            clipping_detected=False,
            guidance_message=(
                "Predominan las frecuencias bajas. Esto por sí solo no confirma una falla de instalación. "
                "Toma una foto del paño para completar el control."
            ),
        )

    if low_band_ratio <= 0.42 and centroid_hz >= 1300.0:
        confidence = min(0.95, round(0.65 + (0.42 - low_band_ratio) * 0.7, 2))
        return AcousticTapResult(
            classification="SOLID_LIKELY",
            low_band_ratio=round(low_band_ratio, 3),
            spectral_centroid_hz=round(centroid_hz, 1),
            rms_energy=round(rms_energy, 2),
            duration_s=round(duration_s, 3),
            sample_rate_hz=sample_rate,
            confidence=confidence,
            clipping_detected=False,
            guidance_message=(
                "Predominan las frecuencias altas. El sonido por sí solo no confirma la calidad de la instalación. "
                "Adjunta foto de respaldo y confirma el estado del control."
            ),
        )

    return AcousticTapResult(
        classification="INCONCLUSIVE_NOISE",
        low_band_ratio=round(low_band_ratio, 3),
        spectral_centroid_hz=round(centroid_hz, 1),
        rms_energy=round(rms_energy, 2),
        duration_s=round(duration_s, 3),
        sample_rate_hz=sample_rate,
        confidence=0.4,
        clipping_detected=False,
        guidance_message=(
            "Resultado no concluyente. Repite el golpe "
            "evitando eco/conversaciones o confirma manualmente."
        ),
    )
