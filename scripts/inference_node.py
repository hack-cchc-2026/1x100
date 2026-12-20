"""Nodo de inferencia liviano para PC con GPU (GTX 1660 · Ollama + faster-whisper)."""

from __future__ import annotations

import os
import hmac
import tempfile
from pathlib import Path
from typing import Any, Literal

import httpx
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated
from aguila.backend.security import SecurityMiddleware, MAX_AUDIO_BYTES, read_upload

OLLAMA_URL = os.getenv("AGUILA_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
NODE_TOKEN = os.getenv("AGUILA_INFERENCE_TOKEN", "").strip()
NODE_TOKEN_REQUIRED = os.getenv("AGUILA_ENV", "development") != "development"
WHISPER_MODEL_NAME = os.getenv("AGUILA_WHISPER_MODEL", "small")
WHISPER_DEVICE = os.getenv("AGUILA_WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE = os.getenv("AGUILA_WHISPER_COMPUTE", "int8")

app = FastAPI(title="Águila Inference Node (GTX 1660)", version="1.0.0",
              docs_url=None if NODE_TOKEN_REQUIRED else "/docs",
              redoc_url=None if NODE_TOKEN_REQUIRED else "/redoc",
              openapi_url=None if NODE_TOKEN_REQUIRED else "/openapi.json")
app.add_middleware(SecurityMiddleware)
_whisper_model: Any = None
_whisper_active_device: str = WHISPER_DEVICE


def _check_auth(authorization: str | None) -> None:
    if not NODE_TOKEN:
        if NODE_TOKEN_REQUIRED:
            raise HTTPException(503, "Autenticación del nodo no configurada.")
        return
    expected = f"Bearer {NODE_TOKEN}"
    if not authorization or not hmac.compare_digest(authorization.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Token inválido.")


def _load_whisper(device: str, compute_type: str) -> Any:
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]

    return WhisperModel(
        WHISPER_MODEL_NAME,
        device=device,
        compute_type=compute_type,
    )


def _get_whisper() -> Any:
    global _whisper_model, _whisper_active_device
    if _whisper_model is None:
        try:
            _whisper_model = _load_whisper(WHISPER_DEVICE, WHISPER_COMPUTE)
            _whisper_active_device = WHISPER_DEVICE
        except (RuntimeError, OSError):
            if WHISPER_DEVICE == "cpu":
                raise
            _whisper_model = _load_whisper("cpu", "int8")
            _whisper_active_device = "cpu"
    return _whisper_model


def _decode_audio_16k(path: Path) -> Any:
    """Decodifica WebM/MP4/WAV a PCM float32 mono 16 kHz compatible con PyAV >= 16."""
    import av  # type: ignore[import-not-found]
    import numpy as np  # type: ignore[import-not-found]

    resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
    chunks: list[Any] = []
    with av.open(str(path), mode="r") as container:
        for frame in container.decode(audio=0):
            for out_frame in resampler.resample(frame):
                chunks.append(out_frame.to_ndarray().reshape(-1))
        for out_frame in resampler.resample(None):
            chunks.append(out_frame.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32, copy=False)


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str = Field(max_length=24000)
    images: list[Annotated[str, StringConstraints(max_length=1_200_000)]] | None = Field(default=None, max_length=4)

class ChatRequest(BaseModel):
    model: str = "gemma4:e2b"
    messages: list[ChatMessage] = Field(min_length=1, max_length=12)
    format: dict[str, Any] | str | None = None
    think: bool | None = None


@app.get("/health")
async def health() -> dict[str, Any]:
    ollama_ok = False
    models: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            res = await client.get(f"{OLLAMA_URL}/api/tags")
            if res.is_success:
                ollama_ok = True
                models = [m.get("name", "") for m in res.json().get("models", [])]
    except httpx.HTTPError:
        ollama_ok = False

    try:
        import faster_whisper  # noqa: F401

        whisper_installed = True
    except ImportError:
        whisper_installed = False

    return {
        "status": "ok" if ollama_ok else "degraded",
        "ollama_url": OLLAMA_URL,
        "ollama_models": models,
        "faster_whisper_installed": whisper_installed,
        "whisper_model": WHISPER_MODEL_NAME,
        "whisper_device": _whisper_active_device,
    }


@app.post("/transcribe")
async def transcribe(
    audio: UploadFile = File(...),
    authorization: str | None = Header(default=None),
) -> dict[str, str]:
    _check_auth(authorization)
    raw = await read_upload(audio, MAX_AUDIO_BYTES)
    if not raw:
        raise HTTPException(status_code=400, detail="Audio vacío.")

    suffix = Path(audio.filename or "voice.webm").suffix or ".webm"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(raw)
        tmp_path = Path(tmp.name)

    try:
        global _whisper_model, _whisper_active_device
        audio_16k = _decode_audio_16k(tmp_path)
        if len(audio_16k) == 0:
            return {"text": ""}
        model = _get_whisper()
        try:
            segments, _ = model.transcribe(
                audio_16k,
                language="es",
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
        except (RuntimeError, OSError):
            if _whisper_active_device == "cpu":
                raise
            _whisper_model = _load_whisper("cpu", "int8")
            _whisper_active_device = "cpu"
            segments, _ = _whisper_model.transcribe(
                audio_16k,
                language="es",
                vad_filter=True,
            )
            text = " ".join(seg.text.strip() for seg in segments).strip()
        return {"text": text}
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="Falta instalar faster-whisper en este nodo.",
        ) from exc
    finally:
        tmp_path.unlink(missing_ok=True)


@app.post("/chat")
async def chat(
    body: ChatRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _check_auth(authorization)
    payload: dict[str, Any] = {
        "model": body.model,
        "messages": [message.model_dump(exclude_none=True) for message in body.messages],
        "stream": False,
        "keep_alive": "15m",
        "options": {"num_ctx": 4096, "temperature": 0.1},
    }
    if body.format is not None:
        payload["format"] = body.format
    if body.think is not None:
        payload["think"] = body.think
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            res = await client.post(f"{OLLAMA_URL}/api/chat", json=payload)
        if not res.is_success:
            raise HTTPException(status_code=502, detail=f"Ollama HTTP {res.status_code}")
        return res.json()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Ollama no disponible.") from exc
