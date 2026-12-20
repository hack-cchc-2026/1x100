"""Adaptadores de notificación y outbox transaccional con TTL anti-ráfaga."""

from __future__ import annotations

import html
import json
import time
from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx

from aguila.backend.report_renderer import RenderedReportBundle, format_clt_datetime
from aguila.backend.storage import AguilaV2Storage, OutboxItem
from aguila.domain.models import DeliveryStatus, ObservationRecord

DispatchOutcome = Literal[
    "PROVIDER_ACCEPTED",
    "OFFLINE_LOCAL",
    "FAILED",
    "TIMEOUT_UNCERTAIN",
]


@dataclass(frozen=True)
class NotificationResult:
    """Resultado observable del intento de entrega al destinatario."""

    outcome: DispatchOutcome
    provider_message_id: str | None = None
    error: str | None = None
    latency_ms: float = 0.0
    sent_parts: tuple[str, ...] = ()


class NotificationChannel(Protocol):
    """Interfaz común para adaptadores simulados o reales."""

    def send_observation(self, obs: ObservationRecord) -> NotificationResult:
        """Envía orden de corrección con referencia contractual."""


class SimulatedTelegramChannel:
    """Adaptador local simulado (``DRY_RUN=true``) sin tráfico externo."""

    def __init__(
        self,
        mode: Literal["ok", "offline", "timeout_uncertain", "error"] = "ok",
    ) -> None:
        """Configura el escenario simulado."""
        self.mode = mode
        self.sent_ids: list[str] = []
        self.sent_report_ids: list[str] = []

    def send_observation(self, obs: ObservationRecord) -> NotificationResult:
        """Simula entrega sin contactar red externa."""
        t0 = time.monotonic()
        if self.mode == "offline":
            return NotificationResult(
                outcome="OFFLINE_LOCAL",
                error="Modo offline local activo.",
                latency_ms=(time.monotonic() - t0) * 1000.0,
            )
        if self.mode == "timeout_uncertain":
            return NotificationResult(
                outcome="TIMEOUT_UNCERTAIN",
                error="Timeout tras envío; resultado incierto en proveedor.",
                latency_ms=(time.monotonic() - t0) * 1000.0,
            )
        if self.mode == "error":
            return NotificationResult(
                outcome="FAILED",
                error="Error transitorio simulado del proveedor.",
                latency_ms=(time.monotonic() - t0) * 1000.0,
            )
        msg_id = f"sim_tg_{len(self.sent_ids) + 1:04d}"
        self.sent_ids.append(obs.observation_id)
        return NotificationResult(
            outcome="PROVIDER_ACCEPTED",
            provider_message_id=msg_id,
            latency_ms=(time.monotonic() - t0) * 1000.0,
        )

    def send_report(self, bundle: RenderedReportBundle) -> NotificationResult:
        """Simula envío de informe sin contactar red externa."""
        t0 = time.monotonic()
        if self.mode == "offline":
            return NotificationResult(
                outcome="OFFLINE_LOCAL",
                error="Modo offline o dry-run activo.",
                latency_ms=(time.monotonic() - t0) * 1000.0,
            )
        if self.mode == "timeout_uncertain":
            return NotificationResult(
                outcome="TIMEOUT_UNCERTAIN",
                error="Timeout simulado al enviar informe.",
                latency_ms=(time.monotonic() - t0) * 1000.0,
            )
        if self.mode == "error":
            return NotificationResult(
                outcome="FAILED",
                error="Error simulado al enviar informe.",
                latency_ms=(time.monotonic() - t0) * 1000.0,
            )
        self.sent_report_ids.append(bundle.report_id)
        return NotificationResult(
            outcome="PROVIDER_ACCEPTED",
            provider_message_id=f"sim_rep_{len(self.sent_report_ids):04d}",
            latency_ms=(time.monotonic() - t0) * 1000.0,
            sent_parts=("card_png", "summary_text", "html_report"),
        )


class TelegramHttpChannel:
    """Adaptador Telegram Bot API protegido por salvaguardas ``dry_run`` y ``offline``."""

    def __init__(
        self,
        bot_token: str,
        chat_id: str,
        dry_run: bool = True,
        offline_mode: bool = True,
        public_url: str = "",
        timeout_s: float = 12.0,
        http_transport: httpx.BaseTransport | None = None,
    ) -> None:
        """Inicializa salvaguardas y parámetros del canal Telegram."""
        self.bot_token = bot_token.strip()
        self.chat_id = chat_id.strip()
        self.dry_run = dry_run
        self.offline_mode = offline_mode
        self.public_url = public_url.strip().rstrip("/")
        self.timeout_s = timeout_s
        self._transport = http_transport

    def is_enabled(self) -> bool:
        return not self.dry_run and not self.offline_mode and bool(self.bot_token) and bool(self.chat_id)

    def _safe_error(self, message: str) -> str:
        if self.bot_token:
            message = message.replace(self.bot_token, "[REDACTED]")
        return message

    def _client(self) -> httpx.Client:
        kwargs: dict[str, Any] = {"timeout": self.timeout_s}
        if self._transport is not None:
            kwargs["transport"] = self._transport
        return httpx.Client(**kwargs)

    def _post_api(
        self,
        client: httpx.Client,
        method: str,
        *,
        data: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> tuple[bool, str | None, str | None, bool]:
        url = f"https://api.telegram.org/bot{self.bot_token}/{method}"
        try:
            res = client.post(url, data=data, json=json_body, files=files)
        except httpx.TimeoutException:
            return False, None, "Timeout al contactar Telegram Bot API.", True
        except httpx.HTTPError as exc:
            return False, None, self._safe_error(f"Error de red Telegram: {exc}"), False

        try:
            body = res.json()
        except ValueError:
            return False, None, f"Respuesta inválida de Telegram (HTTP {res.status_code}).", False

        if not res.is_success or not body.get("ok"):
            desc = str(body.get("description") or f"HTTP {res.status_code}")
            return False, None, self._safe_error(f"Telegram rechazó {method}: {desc}"), False

        result = body.get("result")
        msg_id: str | None = None
        if isinstance(result, dict) and result.get("message_id") is not None:
            msg_id = str(result["message_id"])
        elif isinstance(result, list) and result and isinstance(result[0], dict):
            msg_id = str(result[0].get("message_id") or "")
        return True, msg_id or None, None, False

    def send_observation(self, obs: ObservationRecord) -> NotificationResult:
        """Envía alerta puntual de hallazgo al chat configurado si está habilitado."""
        t0 = time.monotonic()
        if not self.is_enabled():
            return NotificationResult(
                outcome="OFFLINE_LOCAL",
                error="Telegram real deshabilitado (dry_run/offline o sin credenciales).",
                latency_ms=(time.monotonic() - t0) * 1000.0,
            )

        esc = html.escape
        sev = "CRÍTICO" if obs.severity == "CRITICAL" else "ALTO"
        room = obs.room_label or obs.room_code
        contract_line = (
            f"\nContrato: <code>{esc(obs.contract_code)}</code> · {esc(obs.clause_ref)} · SLA {obs.sla_hours} h"
            if obs.contract_match_verified and obs.contract_code
            else ""
        )
        text = (
            f"<b>ÁGUILA · HALLAZGO [{esc(sev)}]</b>\n"
            f"<b>{esc(obs.unit_id)}</b> · {esc(room)} (<code>{esc(obs.step_code)}</code>)\n"
            f"Nota: {esc(obs.inspector_note or obs.summary)}"
            f"{contract_line}\n"
            f"Registrado: {esc(format_clt_datetime(obs.created_at))}"
        )
        with self._client() as client:
            ok, msg_id, err, timed_out = self._post_api(
                client,
                "sendMessage",
                json_body={"chat_id": self.chat_id, "text": text, "parse_mode": "HTML"},
            )
        latency = (time.monotonic() - t0) * 1000.0
        if ok:
            return NotificationResult(
                outcome="PROVIDER_ACCEPTED",
                provider_message_id=msg_id,
                latency_ms=latency,
                sent_parts=("observation_text",),
            )
        return NotificationResult(
            outcome="TIMEOUT_UNCERTAIN" if timed_out else "FAILED",
            error=err,
            latency_ms=latency,
        )

    def send_proposal(self, caption: str, document: bytes) -> NotificationResult:
        """Envía documento HTML con alternativas de remediación para un hallazgo."""
        if not self.is_enabled():
            return NotificationResult(outcome="OFFLINE_LOCAL")
        with self._client() as client:
            ok, mid, err, uncertain = self._post_api(
                client,
                "sendDocument",
                data={"chat_id": self.chat_id, "caption": caption},
                files={"document": ("Aguila_propuesta.html", document, "text/html")},
            )
        return NotificationResult(
            outcome="PROVIDER_ACCEPTED" if ok else ("TIMEOUT_UNCERTAIN" if uncertain else "FAILED"),
            provider_message_id=mid,
            error=err,
        )

    def send_report(self, bundle: RenderedReportBundle) -> NotificationResult:
        """Envía tarjeta PNG, resumen técnico HTML, documento HTML adjunto y fotos."""
        t0 = time.monotonic()
        if not self.is_enabled():
            return NotificationResult(
                outcome="OFFLINE_LOCAL",
                error="Telegram real deshabilitado (dry_run/offline o sin credenciales).",
                latency_ms=(time.monotonic() - t0) * 1000.0,
            )

        sent_parts: list[str] = []
        warnings: list[str] = []
        with self._client() as client:
            # 1. Tarjeta visual minimalista PNG
            ok, card_msg_id, err, timed_out = self._post_api(
                client,
                "sendPhoto",
                data={
                    "chat_id": self.chat_id,
                    "caption": bundle.short_caption_html,
                    "parse_mode": "HTML",
                },
                files={"photo": ("resumen_aguila.png", bundle.card_png, "image/png")},
            )
            if not ok:
                return NotificationResult(
                    outcome="TIMEOUT_UNCERTAIN" if timed_out else "FAILED",
                    error=err,
                    latency_ms=(time.monotonic() - t0) * 1000.0,
                )
            sent_parts.append("card_png")

            # 2. Ficha técnica estructurada + botón opcional al Dashboard HTTPS
            msg_payload: dict[str, Any] = {
                "chat_id": self.chat_id,
                "text": bundle.summary_html,
                "parse_mode": "HTML",
            }
            if self.public_url.startswith("https://"):
                msg_payload["reply_markup"] = {
                    "inline_keyboard": [
                        [{"text": "Abrir Dashboard en Águila", "url": f"{self.public_url}/app"}]
                    ]
                }
            ok_msg, _, err_msg, _ = self._post_api(client, "sendMessage", json_body=msg_payload)
            if ok_msg:
                sent_parts.append("summary_text")
            elif err_msg:
                warnings.append(err_msg)

            # 3. Documento ejecutivo HTML autocontenido (con fotos embebidas)
            ok_doc, _, err_doc, doc_timeout = self._post_api(
                client,
                "sendDocument",
                data={
                    "chat_id": self.chat_id,
                    "caption": "Informe ejecutivo completo · Ábrelo en tu navegador o imprime como PDF.",
                },
                files={"document": (bundle.html_filename, bundle.html_bytes, "text/html")},
            )
            if ok_doc:
                sent_parts.append("html_report")
            elif err_doc:
                warnings.append(err_doc)

            # 4. Evidencias fotográficas reales de los hallazgos (si existen en disco)
            if len(bundle.photo_attachments) == 1:
                fname, raw_jpg, cap = bundle.photo_attachments[0]
                ok_ph, _, err_ph, _ = self._post_api(
                    client,
                    "sendPhoto",
                    data={"chat_id": self.chat_id, "caption": cap},
                    files={"photo": (fname, raw_jpg, "image/jpeg")},
                )
                if ok_ph:
                    sent_parts.append("evidence_photos")
                elif err_ph:
                    warnings.append(err_ph)
            elif len(bundle.photo_attachments) >= 2:
                media_items = []
                files_map: dict[str, tuple[str, bytes, str]] = {}
                for idx, (fname, raw_jpg, cap) in enumerate(bundle.photo_attachments[:10]):
                    attach_key = f"ev_{idx}"
                    media_items.append(
                        {"type": "photo", "media": f"attach://{attach_key}", "caption": cap}
                    )
                    files_map[attach_key] = (fname, raw_jpg, "image/jpeg")
                ok_mg, _, err_mg, _ = self._post_api(
                    client,
                    "sendMediaGroup",
                    data={"chat_id": self.chat_id, "media": json.dumps(media_items, ensure_ascii=False)},
                    files=files_map,
                )
                if ok_mg:
                    sent_parts.append("evidence_photos")
                elif err_mg:
                    warnings.append(err_mg)

        required_parts = {"card_png", "summary_text", "html_report"}
        if bundle.photo_attachments:
            required_parts.add("evidence_photos")
        complete = required_parts.issubset(sent_parts)
        return NotificationResult(
            outcome="PROVIDER_ACCEPTED" if complete else ("TIMEOUT_UNCERTAIN" if (doc_timeout and not ok_doc) else "FAILED"),
            provider_message_id=card_msg_id,
            error="; ".join(warnings) if warnings else (None if complete else "Entrega parcial del informe."),
            latency_ms=(time.monotonic() - t0) * 1000.0,
            sent_parts=tuple(sent_parts),
        )


class OutboxDispatcher:
    """Despacha trabajos persistentes respetando TTL de caducidad."""

    def __init__(
        self,
        storage: AguilaV2Storage,
        channel: NotificationChannel,
        offline_mode: bool = True,
    ) -> None:
        """Inicializa el despachador desacoplado de la captura en terreno."""
        self.storage = storage
        self.channel = channel
        self.offline_mode = offline_mode

    def dispatch_item(
        self,
        item: OutboxItem,
        now_epoch: float | None = None,
    ) -> DeliveryStatus:
        """Despacha un elemento individual del outbox."""
        current_epoch = now_epoch if now_epoch is not None else time.time()
        if current_epoch > item.expires_at_epoch:
            self.storage.update_outbox_result(
                observation_id=item.observation_id,
                outbox_status="EXPIRED_OFFLINE",
                delivery_status="EXPIRED_OFFLINE",
                last_error="TTL de notificación vencido; consolidado en acta.",
            )
            return "EXPIRED_OFFLINE"

        if self.offline_mode:
            self.storage.update_outbox_result(
                observation_id=item.observation_id,
                outbox_status="LOCAL_ONLY",
                delivery_status="LOCAL_ONLY",
                last_error="Modo offline activo; observación guardada localmente.",
            )
            return "LOCAL_ONLY"

        result = self.channel.send_observation(item.payload)
        if result.outcome == "PROVIDER_ACCEPTED" and isinstance(self.channel, SimulatedTelegramChannel):
            self.storage.update_outbox_result(
                observation_id=item.observation_id, outbox_status="SIMULATED",
                delivery_status="LOCAL_ONLY", latency_ms=result.latency_ms,
            )
            return "LOCAL_ONLY"
        if result.outcome == "PROVIDER_ACCEPTED":
            self.storage.update_outbox_result(
                observation_id=item.observation_id,
                outbox_status="PROVIDER_ACCEPTED",
                delivery_status="ALERT_SENT",
                provider_message_id=result.provider_message_id,
                latency_ms=result.latency_ms,
            )
            return "ALERT_SENT"

        if result.outcome == "TIMEOUT_UNCERTAIN":
            self.storage.update_outbox_result(
                observation_id=item.observation_id,
                outbox_status="DELIVERY_UNCERTAIN",
                delivery_status="DELIVERY_UNCERTAIN",
                last_error=result.error,
                latency_ms=result.latency_ms,
            )
            return "DELIVERY_UNCERTAIN"

        if result.outcome == "OFFLINE_LOCAL":
            self.storage.update_outbox_result(
                observation_id=item.observation_id,
                outbox_status="LOCAL_ONLY",
                delivery_status="LOCAL_ONLY",
                last_error=result.error,
                latency_ms=result.latency_ms,
            )
            return "LOCAL_ONLY"

        self.storage.update_outbox_result(
            observation_id=item.observation_id,
            outbox_status="DELIVERY_FAILED",
            delivery_status="DELIVERY_FAILED",
            last_error=result.error,
            latency_ms=result.latency_ms,
        )
        return "DELIVERY_FAILED"

    def flush_pending(self, now_epoch: float | None = None) -> dict[str, int]:
        """Procesa todos los elementos pendientes respetando TTL."""
        counts: dict[str, int] = {}
        for item in self.storage.list_pending_outbox():
            status = self.dispatch_item(item, now_epoch=now_epoch)
            counts[status] = counts.get(status, 0) + 1
        return counts
