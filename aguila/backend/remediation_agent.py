"""Servicio del agente de soluciones: textos opcionales por modelo, cifras deterministas.

Reutiliza la misma integración que el copiloto (``AGUILA_INFERENCE_URL``, endpoint
``/chat`` estilo Ollama, modelo ``AGUILA_LLM_MODEL``). El proveedor del modelo sigue
pendiente de decisión del equipo: sin modelo configurado, o si responde mal, todo
funciona en modo determinista y sin red.

El modelo solo redacta la justificación de cada opción y el resumen del plan. No
puede cambiar costos, plazos ni la opción recomendada, y nunca elige por la persona.
"""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime
from typing import Any

import httpx
from pydantic import BaseModel, Field

from aguila.domain.models import InspectionStepDefinition, ObservationRecord
from aguila.backend.agent import restricted_remote_reply
from aguila.backend.foundry import FoundryClient, legacy_enabled
from aguila.domain.remediation import (
    RemediationPlan,
    RemediationPlanner,
    RemediationProposal,
)

logger = logging.getLogger("aguila.remediation")

SYSTEM_PROMPT = (
    "Eres Águila, agente de soluciones para hallazgos de terminaciones en obras de Chile. "
    "Escribe EXCLUSIVAMENTE en español de Chile, claro y breve. "
    "Recibes un hallazgo y opciones de reparación con cifras ya calculadas. "
    "No inventes ni cambies cifras, precios, fechas ni normas; no escribas montos ni el signo $. "
    "No elijas por la persona: la decisión es del encargado de obra. "
    "Nunca afirmes que algo es una cotización real ni un dictamen normativo."
)

_MONEY_RE = re.compile(r"\$|\bCLP\b|\d{1,3}(?:\.\d{3})+")


class _OptionText(BaseModel):
    option_id: str
    justificacion: str = Field(description="1 frase: por qué conviene o no esta opción.")


class _ProposalText(BaseModel):
    opciones: list[_OptionText]


class _PlanText(BaseModel):
    resumen: str = Field(description="2 frases que resumen el plan para el encargado de obra.")


def _clean(text: str, limit: int = 320) -> str | None:
    """Acepta texto del modelo solo si no trae montos ni formato raro."""
    value = re.sub(r"\s{2,}", " ", (text or "").strip())
    if (not value or _MONEY_RE.search(value) or "{" in value
            or restricted_remote_reply(value)
            or re.search(r"\b(?:F30[- ]?1|retenci[oó]n|aprobar\w*\s+(?:el )?estado de pago)\b", value, re.IGNORECASE)):
        return None
    return value[:limit]


def default_plan_summary(plan: RemediationPlan) -> str:
    sched = plan.programacion
    if sched.cumple_plazo_contractual is False:
        plazo = "no alcanza el plazo contractual"
    elif sched.cumple_plazo_contractual:
        plazo = "entra en el plazo contractual"
    else:
        plazo = "sin plazo contractual asociado"
    return (
        f"{plan.titulo}: {sched.horas_trabajo:g} h de trabajo en {len(sched.tareas)} tareas, "
        f"con término estimado {sched.termino[:16].replace('T', ' ')}; {plazo}."
    )


class RemediationAgentService:
    """Orquesta propuesta y plan; el modelo remoto es opcional."""

    def __init__(
        self,
        planner: RemediationPlanner,
        inference_url: str | None = None,
        inference_token: str | None = None,
        model_name: str | None = None,
        foundry: FoundryClient | None = None,
    ) -> None:
        self.planner = planner
        self.foundry = foundry
        self.inference_url = (
            inference_url if inference_url is not None else os.getenv("AGUILA_INFERENCE_URL", "")
        ).rstrip("/")
        self.inference_token = (
            inference_token if inference_token is not None else os.getenv("AGUILA_INFERENCE_TOKEN", "")
        ).strip()
        self.model_name = (
            model_name if model_name is not None else os.getenv("AGUILA_LLM_MODEL", "gemma4:e2b")
        ).strip() or "gemma4:e2b"
        if foundry is not None or (inference_url is None and not legacy_enabled()):
            self.inference_url = ""
            self.inference_token = ""
        if foundry is not None:
            self.model_name = foundry.agent_label("remediation")

    @property
    def remote_configured(self) -> bool:
        return self.foundry.configured if self.foundry else bool(self.inference_url)

    async def propose(
        self,
        observation: ObservationRecord,
        step: InspectionStepDefinition | None,
        start: datetime,
    ) -> RemediationProposal:
        proposal = self.planner.propose_options(observation, step, start)
        if not self.remote_configured:
            return proposal
        context = {
            "hallazgo": {
                "tipo": proposal.hallazgo_tipo,
                "nota_inspector": observation.inspector_note,
                "resumen": observation.summary,
            },
            "contexto_obra": proposal.contexto_obra.impacto if proposal.contexto_obra else None,
            "recomendacion_id": proposal.recomendacion_id,
            "motivo_recomendacion": proposal.motivo_recomendacion,
            "opciones": [
                {
                    "option_id": o.option_id,
                    "titulo": o.titulo,
                    "descripcion": o.descripcion,
                    "cuando_conviene": o.cuando_conviene,
                    "riesgos": o.riesgos,
                    "cumple_plazo_contractual": o.resumen.cumple_plazo_contractual,
                }
                for o in proposal.opciones
            ],
            "instruccion": (
                "Escribe una justificación de 1 frase para cada option_id. Si hay "
                "contexto_obra, considera si la actividad va en ruta crítica."
            ),
        }
        parsed = await self._chat(context, _ProposalText)
        if parsed is None:
            return proposal
        allowed = {option.option_id for option in proposal.opciones}
        texts = {t.option_id: _clean(t.justificacion) for t in parsed.opciones if t.option_id in allowed}
        if not any(texts.values()):
            return proposal
        for opt in proposal.opciones:
            if texts.get(opt.option_id):
                opt.justificacion = texts[opt.option_id] or opt.justificacion
        proposal.engine = "REMOTE_LLM"
        return proposal

    async def plan(
        self,
        observation: ObservationRecord,
        step: InspectionStepDefinition | None,
        option_id: str,
        start: datetime,
    ) -> tuple[RemediationPlan, str]:
        plan = self.planner.build_plan(observation, step, option_id, start)
        plan.resumen = default_plan_summary(plan)
        if not self.remote_configured:
            return plan, "DETERMINISTIC_FALLBACK"
        context = {
            "opcion_elegida_por_persona": plan.titulo,
            "tareas": [t.nombre for t in plan.programacion.tareas],
            "horas_trabajo": plan.programacion.horas_trabajo,
            "cumple_plazo_contractual": plan.programacion.cumple_plazo_contractual,
            "instruccion": "Resume el plan en 2 frases sin montos.",
        }
        parsed = await self._chat(context, _PlanText)
        text = _clean(parsed.resumen, 400) if parsed else None
        if not text:
            return plan, "DETERMINISTIC_FALLBACK"
        plan.resumen = text
        return plan, "REMOTE_LLM"

    async def _chat(self, context: dict[str, Any], schema: type[BaseModel]) -> Any:
        payload: dict[str, Any] = {
            "model": self.model_name,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
            ],
            "format": schema.model_json_schema(),
        }
        if "gemma4" in self.model_name.lower():
            payload["think"] = False
        headers = {"Authorization": f"Bearer {self.inference_token}"} if self.inference_token else {}
        try:
            if self.foundry is not None:
                content = await self.foundry.complete("remediation", payload, timeout=12)
            else:
                async with httpx.AsyncClient(timeout=24.0) as client:
                    res = await client.post(f"{self.inference_url}/chat", headers=headers, json=payload)
                if not res.is_success:
                    return None
                content = (res.json().get("message") or {}).get("content", "")
            data = json.loads(content) if isinstance(content, str) else content
            return schema.model_validate(data)
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            logger.info("remediation_chat fallback: %s", type(exc).__name__)
            return None
