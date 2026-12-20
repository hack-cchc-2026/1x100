"""Cliente REST de agentes versionados de Azure Foundry.

El backend conserva la validación de esquemas, las decisiones y los fallbacks.
Las credenciales no llegan al navegador ni se incluyen en mensajes de error.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import shutil
import subprocess
import time
from typing import Any
from urllib.parse import urlparse

import httpx

logger = logging.getLogger("aguila.foundry")

AGENT_NAMES = {
    "conversation": "Conversacional",
    "visual": "Visual",
    "remediation": "Reparacion",
    "report": "Reportador",
}
AGENT_RESOURCE = "https://ai.azure.com"
SPEECH_RESOURCE = "https://cognitiveservices.azure.com"


def legacy_enabled() -> bool:
    """Historical inference is opt-in. An old URL alone cannot activate it."""
    return os.getenv("AGUILA_INFERENCE_PROVIDER", "offline").strip().lower() == "legacy"


def _valid_endpoint(value: str, suffixes: tuple[str, ...], project: bool = False) -> bool:
    try:
        parsed = urlparse(value)
        host = parsed.hostname or ""
        if parsed.port not in (None, 443):
            return False
    except ValueError:
        return False
    return (
        parsed.scheme == "https" and any(host.endswith(suffix) for suffix in suffixes)
        and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment
        and (bool(re.fullmatch(r"/api/projects/[A-Za-z0-9_-]+", parsed.path)) if project
             else parsed.path in ("", "/"))
    )


class FoundryClient:
    """Shared, stateless Responses API client with cached Entra credentials."""

    def __init__(self, endpoint: str, auth_mode: str = "cli") -> None:
        self.endpoint = endpoint.rstrip("/")
        self.auth_mode = auth_mode
        self.tenant_id = os.getenv("AZURE_TENANT_ID", "").strip()
        self.client_id = os.getenv("AZURE_CLIENT_ID", "").strip()
        self.client_secret = os.getenv("AZURE_CLIENT_SECRET", "").strip()
        self.versions = {
            role: os.getenv(f"AGUILA_FOUNDRY_{role.upper()}_VERSION", "3").strip()
            for role in AGENT_NAMES
        }
        self.stt_endpoint = os.getenv("AGUILA_AZURE_STT_ENDPOINT", "").rstrip("/")
        self.stt_deployment = os.getenv("AGUILA_AZURE_STT_DEPLOYMENT", "").strip()
        self._tokens: dict[str, tuple[str, float]] = {}
        self._token_lock = asyncio.Lock()

    @classmethod
    def from_env(cls) -> FoundryClient | None:
        if os.getenv("AGUILA_INFERENCE_PROVIDER", "").strip().lower() != "foundry":
            return None
        return cls(
            os.getenv("AGUILA_FOUNDRY_ENDPOINT", ""),
            os.getenv("AGUILA_FOUNDRY_AUTH", "cli").strip().lower(),
        )

    @property
    def configured(self) -> bool:
        valid_auth = (
            (self.auth_mode == "cli" and bool(shutil.which("az")))
            or (self.auth_mode == "service_principal"
                and bool(re.fullmatch(r"[A-Za-z0-9.-]+", self.tenant_id))
                and bool(self.client_id and self.client_secret))
        )
        return (
            valid_auth and _valid_endpoint(self.endpoint, (".services.ai.azure.com",), project=True)
            and all(re.fullmatch(r"[0-9]+", version) for version in self.versions.values())
        )

    @property
    def stt_configured(self) -> bool:
        return (
            self.configured and bool(self.stt_deployment)
            and _valid_endpoint(self.stt_endpoint, (".openai.azure.com", ".cognitiveservices.azure.com"))
        )

    def agent_label(self, role: str) -> str:
        return f"{AGENT_NAMES[role]} v{self.versions[role]} · Azure Foundry"

    @staticmethod
    def _cli_credential(resource: str) -> tuple[str, float]:
        executable = shutil.which("az")
        if not executable:
            raise ValueError("No hay una sesión Azure CLI disponible.")
        try:
            result = subprocess.run(
                [executable, "account", "get-access-token", "--resource", resource,
                 "--output", "json", "--only-show-errors"],
                capture_output=True, text=True, check=True, timeout=8,
            )
            payload = json.loads(result.stdout)
            token = payload.get("accessToken")
            if not token:
                raise ValueError("No se recibió un token de Azure.")
            return token, float(payload.get("expires_on") or time.time() + 300)
        except (OSError, subprocess.SubprocessError, ValueError, TypeError) as exc:
            raise ValueError("No se pudo obtener la credencial de Azure.") from exc

    async def _token(self, resource: str) -> str:
        async with self._token_lock:
            cached = self._tokens.get(resource)
            if cached and cached[1] > time.time() + 60:
                return cached[0]
            if self.auth_mode == "cli":
                token, expires_at = await asyncio.to_thread(self._cli_credential, resource)
            elif self.auth_mode == "service_principal":
                async with httpx.AsyncClient(timeout=5) as client:
                    response = await client.post(
                        f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token",
                        data={
                            "client_id": self.client_id, "client_secret": self.client_secret,
                            "grant_type": "client_credentials", "scope": f"{resource}/.default",
                        },
                    )
                    response.raise_for_status()
                payload = response.json()
                token = payload.get("access_token")
                if not token:
                    raise ValueError("Azure no devolvió una credencial.")
                expires_at = time.time() + float(payload.get("expires_in", 300))
            else:
                raise ValueError("Autenticación Foundry no configurada.")
            self._tokens[resource] = (token, expires_at)
            return token

    async def complete(
        self, role: str, payload: dict[str, Any], timeout: float, max_output_tokens: int = 1000,
    ) -> str:
        if not self.configured:
            raise ValueError("Azure Foundry no está configurado.")
        schema_text = json.dumps(payload["format"], ensure_ascii=False)
        messages = [{"type": "message", "role": "developer", "content": [{
            "type": "input_text",
            "text": "Devuelve un objeto con la propiedad result que cumpla este esquema: " + schema_text,
        }]}]
        for message in payload["messages"]:
            content = [{"type": "input_text", "text": message["content"]}]
            content.extend(
                {"type": "input_image", "image_url": f"data:image/jpeg;base64,{photo}", "detail": "auto"}
                for photo in message.get("images", [])
            )
            messages.append({
                "type": "message",
                "role": "developer" if message["role"] == "system" else message["role"],
                "content": content,
            })
        body = {
            "agent_reference": {
                "type": "agent_reference", "name": AGENT_NAMES[role], "version": self.versions[role],
            },
            "input": messages,
            "store": False,
            "max_output_tokens": max_output_tokens,
        }

        async def request() -> str:
            token = await self._token(AGENT_RESOURCE)
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    f"{self.endpoint}/openai/v1/responses",
                    headers={"Authorization": f"Bearer {token}"}, json=body,
                )
                response.raise_for_status()
            result = response.json()
            if result.get("status") != "completed":
                raise ValueError("Respuesta Foundry incompleta.")
            texts = []
            for item in result.get("output", []):
                if item.get("type") == "reasoning":
                    continue
                if item.get("type") != "message":
                    raise ValueError("Foundry devolvió una herramienta no permitida.")
                for part in item.get("content", []):
                    if part.get("type") != "output_text":
                        raise ValueError("Foundry no devolvió una respuesta estructurada.")
                    texts.append(part["text"])
            if not texts:
                raise ValueError("Foundry no devolvió texto.")
            envelope = json.loads("".join(texts))
            if not isinstance(envelope, dict) or set(envelope) != {"result"} or not isinstance(envelope["result"], dict):
                raise ValueError("Formato Foundry inválido.")
            return json.dumps(envelope["result"], ensure_ascii=False)
        try:
            return await asyncio.wait_for(request(), timeout=timeout)
        except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            logger.info("foundry_fallback agent=%s error=%s", AGENT_NAMES[role], type(exc).__name__)
            raise ValueError("Agente Foundry no disponible.") from exc

    async def transcribe(self, raw: bytes, filename: str, timeout: float) -> str:
        if not self.stt_configured:
            return ""
        extension = filename.rsplit(".", 1)[-1].lower()
        formats = {"webm": "audio/webm", "mp4": "audio/mp4", "m4a": "audio/mp4",
                   "ogg": "audio/ogg", "wav": "audio/wav"}
        if extension not in formats:
            return ""
        mime = formats[extension]

        async def request() -> str:
            token = await self._token(SPEECH_RESOURCE)
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    f"{self.stt_endpoint}/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {token}"},
                    data={"model": self.stt_deployment, "language": "es", "response_format": "json"},
                    files={"file": (f"voice.{extension}", raw, mime)},
                )
                response.raise_for_status()
            text = str(response.json().get("text") or "").strip()
            return text if len(text) <= 4000 else ""
        try:
            return await asyncio.wait_for(request(), timeout=timeout)
        except (TimeoutError, httpx.HTTPError, ValueError, TypeError, AttributeError):
            return ""
