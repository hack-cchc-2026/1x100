"""Reconocimiento opcional de fotos con Florence-2 (sugerencia, nunca decisión).

El modelo describe la foto en inglés y este módulo traduce esa descripción a una
sugerencia de elemento constructivo y de los controles del protocolo que calzan.
Invariante: la sugerencia la confirma el inspector y nunca cierra un hallazgo.

El modelo es opcional. Si está apagado, si faltan ``torch``/``transformers`` o si
los pesos no están en disco, ``describe`` devuelve ``None`` y el resto de la
aplicación sigue igual.
"""

from __future__ import annotations

import io
import logging
import os
import re
import threading
from dataclasses import dataclass, field
from typing import Any, Protocol

logger = logging.getLogger(__name__)

DEFAULT_MODEL_ID = "florence-community/Florence-2-base"
TASK = "<DETAILED_CAPTION>"
MAX_PHOTO_BYTES = 8 * 1024 * 1024


@dataclass(frozen=True)
class ElementRule:
    code: str
    label: str
    any_of: tuple[str, ...]
    all_of: tuple[str, ...] = ()
    step_codes: tuple[str, ...] = ()


# El orden importa en empates: lo más específico primero.
ELEMENT_RULES: tuple[ElementRule, ...] = (
    ElementRule("SELLO_SILICONA", "sello de silicona", ("silicone", "sealant", "caulk"),
                step_codes=("SELLO_SILICONA_TINA", "CUBIERTA_Y_SELLO_LAVAPLATOS")),
    ElementRule("DESAGUE", "desagüe o rejilla de piso", ("drain", "grate", "floor drain"),
                step_codes=("PENDIENTE_DESAGUE",)),
    ElementRule("TINA_DUCHA", "tina o receptáculo de ducha", ("bathtub", "tub", "shower"),
                step_codes=("SELLO_SILICONA_TINA", "PENDIENTE_DESAGUE")),
    ElementRule("LAVAPLATOS", "lavaplatos y cubierta", ("kitchen sink", "countertop", "counter top"),
                step_codes=("CUBIERTA_Y_SELLO_LAVAPLATOS",)),
    ElementRule("TABLERO", "tablero eléctrico", ("electrical panel", "breaker", "circuit", "fuse box",
                                                  "switchboard", "electrical box"),
                step_codes=("DIFERENCIAL_Y_ROTULACION",)),
    ElementRule("PISO_CERAMICO", "piso de cerámica o porcelanato",
                ("tile", "tiles", "tiled", "porcelain", "ceramic"), all_of=("floor",),
                step_codes=("CERAMICA_ADHERENCIA",)),
    ElementRule("MURO_CERAMICO", "muro con cerámica", ("tile", "tiles", "tiled", "porcelain", "ceramic"),
                all_of=("wall",), step_codes=("CERAMICA_ADHERENCIA", "CERAMICA_MURO_COCINA")),
    ElementRule("CERAMICA", "revestimiento cerámico", ("tile", "tiles", "tiled", "porcelain", "ceramic"),
                step_codes=("CERAMICA_ADHERENCIA", "CERAMICA_MURO_COCINA")),
    ElementRule("PUERTA_VENTANA", "puerta o ventana", ("door", "doors", "window", "windows"),
                step_codes=("PUERTAS_VENTANAS_Y_PINTURA",)),
    ElementRule("PINTURA", "muro pintado", ("paint", "painted"),
                step_codes=("PUERTAS_VENTANAS_Y_PINTURA",)),
)

# Pistas de estado. Solo se informan si el modelo las nombra; nunca se infiere un defecto.
STATE_RULES: tuple[tuple[tuple[str, ...], str], ...] = (
    (("crack", "cracked", "cracks", "broken", "chipped", "fracture"), "posible fisura, quiebre o desconche"),
    (("stain", "stains", "stained", "mold", "mould", "mildew", "dirty"), "posible mancha, suciedad o moho"),
    (("water", "puddle", "wet", "leak", "leaking"), "posible agua o empozamiento"),
    (("gap", "gaps", "missing", "loose", "peeling"), "posible separación, falta de material o desprendimiento"),
)
NO_STATE = "estado no determinable por la foto (confírmalo con la prueba física)"


@dataclass
class VisionSuggestion:
    caption: str
    element_code: str | None
    element_label: str | None
    step_codes: list[str] = field(default_factory=list)
    state_hint: str = NO_STATE
    matched_terms: list[str] = field(default_factory=list)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def _has(text: str, words: set[str], term: str) -> bool:
    return term in text if " " in term else term in words


def suggest_from_caption(caption: str) -> VisionSuggestion:
    """Convierte la descripción del modelo en una sugerencia de elemento y estado."""
    text = " ".join(caption.lower().split())
    words = _words(text)
    best: tuple[int, ElementRule, list[str]] | None = None
    for rule in ELEMENT_RULES:
        if rule.all_of and not all(_has(text, words, t) for t in rule.all_of):
            continue
        hits = [t for t in rule.any_of if _has(text, words, t)]
        if hits and (best is None or len(hits) > best[0]):
            best = (len(hits), rule, hits + list(rule.all_of))
    state = NO_STATE
    state_terms: list[str] = []
    for terms, label in STATE_RULES:
        found = [t for t in terms if t in words]
        if found:
            state, state_terms = label, found
            break
    if best is None:
        return VisionSuggestion(caption, None, None, [], state, state_terms)
    _, rule, terms = best
    return VisionSuggestion(caption, rule.code, rule.label, list(rule.step_codes), state, terms + state_terms)


class PhotoDescriber(Protocol):
    """Costura para cambiar de modelo de visión sin tocar el endpoint."""

    @property
    def model_id(self) -> str: ...

    def status(self) -> dict[str, Any]: ...

    def describe(self, image_bytes: bytes) -> str | None: ...


class DisabledDescriber:
    model_id = "disabled"

    def status(self) -> dict[str, Any]:
        return {"enabled": False, "available": False, "reason": "AGUILA_VISION_ENABLED=false"}

    def describe(self, image_bytes: bytes) -> str | None:
        return None


class Florence2Describer:
    """Florence-2 en CPU, cargado de forma perezosa y solo desde disco por defecto."""

    def __init__(self, model_id: str = DEFAULT_MODEL_ID, allow_download: bool = False) -> None:
        self.model_id = model_id
        self.allow_download = allow_download
        self._lock = threading.Lock()
        self._model: Any = None
        self._processor: Any = None
        self._error: str | None = None

    def status(self) -> dict[str, Any]:
        return {
            "enabled": True,
            "available": self._error is None,
            "loaded": self._model is not None,
            "model": self.model_id,
            "reason": self._error,
        }

    def _load(self) -> bool:
        if self._model is not None:
            return True
        if self._error is not None:
            return False
        try:
            import torch  # noqa: F401
            from transformers import AutoProcessor, Florence2ForConditionalGeneration

            local_only = not self.allow_download
            self._processor = AutoProcessor.from_pretrained(self.model_id, local_files_only=local_only)
            self._model = Florence2ForConditionalGeneration.from_pretrained(
                self.model_id, local_files_only=local_only
            ).eval()
            return True
        except Exception as exc:  # noqa: BLE001 — sin modelo, la app sigue igual
            self._error = f"Modelo de visión no disponible: {type(exc).__name__}"
            logger.warning("Florence-2 no disponible (%s): %s", self.model_id, exc)
            return False

    def describe(self, image_bytes: bytes) -> str | None:
        with self._lock:
            if not self._load():
                return None
            try:
                import torch
                from PIL import Image

                image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
                image.thumbnail((1280, 1280))
                inputs = self._processor(text=TASK, images=image, return_tensors="pt")
                with torch.no_grad():
                    ids = self._model.generate(
                        input_ids=inputs["input_ids"],
                        pixel_values=inputs["pixel_values"],
                        max_new_tokens=128,
                        num_beams=3,
                    )
                raw = self._processor.batch_decode(ids, skip_special_tokens=False)[0]
                parsed = self._processor.post_process_generation(raw, task=TASK, image_size=image.size)
                return str(parsed.get(TASK, "")).strip() or None
            except Exception as exc:  # noqa: BLE001 — una foto mala no tumba el servicio
                logger.warning("Florence-2 falló al describir la foto: %s", exc)
                return None


def describer_from_env() -> PhotoDescriber:
    if os.getenv("AGUILA_VISION_ENABLED", "false").strip().lower() != "true":
        return DisabledDescriber()
    return Florence2Describer(
        model_id=os.getenv("AGUILA_VISION_MODEL", DEFAULT_MODEL_ID).strip() or DEFAULT_MODEL_ID,
        allow_download=os.getenv("AGUILA_VISION_ALLOW_DOWNLOAD", "false").strip().lower() == "true",
    )
