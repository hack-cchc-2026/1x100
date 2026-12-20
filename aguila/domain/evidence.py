"""Bóveda de evidencia atómica (<150 KB, sin EXIF, anti-sobrescritura por SHA-256)."""

from __future__ import annotations

import hashlib
import io
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from aguila.domain.models import PhotoQualityResult

SAFE_FILE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,100}$")
ALLOWED_EXTS = {"jpg", "wav"}
MAX_PHOTO_PIXELS = 20_000_000


def open_jpeg(image_bytes: bytes) -> Image.Image:
    """Restrict the decoder and reject oversized dimensions before pixel decoding."""
    if not image_bytes.startswith(b"\xff\xd8\xff"):
        raise ValueError("Se requiere una imagen JPEG.")
    image = Image.open(io.BytesIO(image_bytes), formats=["JPEG"])
    if image.width * image.height > MAX_PHOTO_PIXELS:
        image.close()
        raise ValueError("Imagen demasiado grande.")
    return image


def evaluate_photo_quality(
    image_bytes: bytes,
    min_sharpness: float = 60.0,
    min_brightness: float = 30.0,
    max_brightness: float = 245.0,
) -> PhotoQualityResult:
    """Evalúa nitidez (varianza del Laplaciano 2D) e iluminación tras normalizar orientación EXIF."""
    with open_jpeg(image_bytes) as img:
        normalized = ImageOps.exif_transpose(img)
        gray = normalized.convert("L")
        gray.thumbnail((640, 640), Image.Resampling.BILINEAR)
        width, height = gray.size
        arr = np.asarray(gray, dtype=np.float64)

    brightness = float(np.mean(arr))
    if arr.shape[0] < 3 or arr.shape[1] < 3:
        sharpness = 0.0
    else:
        laplacian = (
            arr[:-2, 1:-1]
            + arr[2:, 1:-1]
            + arr[1:-1, :-2]
            + arr[1:-1, 2:]
            - 4.0 * arr[1:-1, 1:-1]
        )
        sharpness = float(np.var(laplacian))

    issues: list[str] = []
    if min(width, height) < 240 or max(width, height) < 320:
        issues.append("Resolución insuficiente; acerca el celular y repite la captura.")
    # Misma heurística direccional que el cliente, sobre la escala de análisis.
    if arr.shape[0] >= 3 and arr.shape[1] >= 3:
        center = arr[1:-1, 1:-1]
        gx = float(np.mean((arr[1:-1, 2:] - center) ** 2))
        gy = float(np.mean((arr[2:, 1:-1] - center) ** 2))
        ratio = min(gx, gy) / max(gx, gy) if max(gx, gy) > 1e-6 else 1.0
        if ratio < 0.25 and min(gx, gy) < 10 and sharpness < 160:
            issues.append("Foto movida; estabiliza el celular y repite la captura.")
    if sharpness < max(60.0, min_sharpness):
        issues.append(
            f"Foto con baja nitidez ({sharpness:.1f} < {max(60.0, min_sharpness):.1f}); "
            "estabiliza el celular antes de continuar."
        )
    if brightness < min_brightness or float(np.mean(arr <= 5)) >= 0.7:
        issues.append(
            f"Foto subexpuesta (brillo medio {brightness:.1f} o zonas oscuras dominantes); "
            "mejora la iluminación o usa flash."
        )
    if brightness > max_brightness or float(np.mean(arr >= 250)) >= 0.7:
        issues.append(
            f"Foto sobreexpuesta (brillo medio {brightness:.1f} o zonas saturadas dominantes); "
            "evita reflejo directo."
        )

    return PhotoQualityResult(
        is_acceptable=not issues,
        sharpness_laplacian=round(sharpness, 2),
        mean_brightness=round(brightness, 2),
        issues=issues,
    )


@dataclass(frozen=True)
class SavedEvidence:
    """Resultado de almacenamiento atómico de evidencia protegida."""

    file_id: str
    ext: str
    path: Path
    relative_url: str
    size_bytes: int
    sha256: str


class EvidenceVault:
    """Almacena fotos JPEG (<150 KB, sin EXIF) y WAV verificando SHA-256."""

    def __init__(self, evidence_dir: Path, max_bytes: int = 153_600) -> None:
        self.evidence_dir = evidence_dir.resolve()
        self.evidence_dir.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes

    def resolve_safe_path(self, file_id: str, ext: str = "jpg") -> Path:
        """Resuelve ``<file_id>.<ext>`` impidiendo path traversal."""
        if not SAFE_FILE_ID_RE.match(file_id):
            raise ValueError(f"Identificador de evidencia inválido: {file_id!r}")
        if ext not in ALLOWED_EXTS:
            raise ValueError(f"Extensión no permitida: {ext!r}")
        target = (self.evidence_dir / f"{file_id}.{ext}").resolve()
        if self.evidence_dir not in target.parents:
            raise ValueError("Ruta fuera del directorio autorizado de evidencia.")
        return target

    def _compress_jpeg(self, image: Image.Image) -> bytes:
        """Normaliza orientación EXIF y re-codifica JPEG limpio sin metadatos."""
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        # Crear imagen nueva sin EXIF/GPS para proteger metadatos personales.
        clean = Image.new("RGB", rgb.size)
        clean.paste(rgb)

        for quality in (82, 70, 58, 46, 34, 24):
            buf = io.BytesIO()
            clean.save(buf, format="JPEG", quality=quality, optimize=True)
            data = buf.getvalue()
            if len(data) <= self.max_bytes:
                return data
        for scale in (0.75, 0.5, 0.35):
            resized = clean.resize(
                (max(1, int(clean.width * scale)), max(1, int(clean.height * scale)))
            )
            buf = io.BytesIO()
            resized.save(buf, format="JPEG", quality=35, optimize=True)
            data = buf.getvalue()
            if len(data) <= self.max_bytes:
                return data
        raise RuntimeError(
            f"No fue posible comprimir la evidencia por debajo de {self.max_bytes} bytes."
        )

    def _write_atomic(self, target: Path, data: bytes) -> str:
        """Escribe mediante archivo temporal y verifica SHA-256 contra duplicados."""
        digest = hashlib.sha256(data).hexdigest()
        if target.exists():
            existing_digest = hashlib.sha256(target.read_bytes()).hexdigest()
            if existing_digest == digest:
                return digest
            raise FileExistsError(
                f"Evidencia {target.name} ya existe con distinto contenido SHA-256."
            )
        tmp_path = target.with_name(f"{target.name}.{os.getpid()}.tmp")
        try:
            tmp_path.write_bytes(data)
            os.replace(tmp_path, target)
        finally:
            if tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
        return digest

    def save_jpeg(self, file_id: str, image_bytes: bytes) -> SavedEvidence:
        """Comprime, limpia EXIF y guarda JPEG de forma atómica."""
        target = self.resolve_safe_path(file_id, ext="jpg")
        with open_jpeg(image_bytes) as img:
            compressed = self._compress_jpeg(img)
        digest = self._write_atomic(target, compressed)
        return SavedEvidence(
            file_id=file_id,
            ext="jpg",
            path=target,
            relative_url=f"/api/v1/evidence/{file_id}.jpg",
            size_bytes=len(compressed),
            sha256=digest,
        )

    def save_wav(self, file_id: str, wav_bytes: bytes) -> SavedEvidence:
        """Guarda evidencia de audio WAV de forma atómica verificando SHA-256."""
        target = self.resolve_safe_path(file_id, ext="wav")
        digest = self._write_atomic(target, wav_bytes)
        return SavedEvidence(
            file_id=file_id,
            ext="wav",
            path=target,
            relative_url=f"/api/v1/evidence/{file_id}.wav",
            size_bytes=len(wav_bytes),
            sha256=digest,
        )
