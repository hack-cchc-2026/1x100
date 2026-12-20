"""Organización de informes: Foundry ordena referencias, Águila conserva los hechos."""

from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict

from aguila.backend.foundry import FoundryClient
from aguila.domain.models import ControlInstance, InspectionReportVersion, ObservationRecord, ReportOrganization


class OrderReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ordered_observation_ids: list[str]
    ordered_pending_ids: list[str]


def _permutation(actual: list[str], expected: list[str]) -> bool:
    return len(actual) == len(expected) and set(actual) == set(expected)


class ReportAgentService:
    def __init__(self, foundry: FoundryClient | None) -> None:
        self.foundry = foundry

    async def organize(
        self, report: InspectionReportVersion, controls: list[ControlInstance],
        observations: list[ObservationRecord],
    ) -> ReportOrganization:
        pending_ids = [str(item["instance_id"]) for item in report.omitted_controls]
        pending_set = set(pending_ids)
        pending = [control for control in controls if control.instance_id in pending_set]
        local_ids = [o.observation_id for o in sorted(
            observations, key=lambda o: (o.status == "VERIFIED_CLOSED", o.severity != "CRITICAL", o.created_at)
        )]
        local_pending = [c.instance_id for c in sorted(
            pending, key=lambda c: (c.severity != "CRITICAL", c.room_index, c.step_order)
        )]
        fallback = ReportOrganization(
            engine="DETERMINISTIC_FALLBACK",
            ordered_observation_ids=local_ids, ordered_pending_ids=local_pending,
        )
        if not self.foundry or not self.foundry.configured or not (local_ids or local_pending):
            return fallback
        if len(local_ids) + len(local_pending) > 80:
            return fallback

        # Only structured facts, no PDF, evidence bytes, personal identifiers, costs or free-form notes.
        context = {
            "hallazgos": [
                {"id": o.observation_id, "recinto": o.room_code, "control": o.step_code,
                 "especialidad": o.specialty, "severidad": o.severity, "estado": o.status,
                 "evidencia_pendiente": o.evidence_pending, "revision": o.review_status,
                 "contrato_verificado": o.contract_match_verified, "comparacion_acustica": o.local_comparison}
                for o in observations
            ],
            "pendientes": [
                {"id": c.instance_id, "recinto": c.room_code, "control": c.step_code,
                 "especialidad": c.specialty, "severidad": c.severity, "estado": c.control_state,
                 "evidencia_faltante": [kind for kind in c.required_evidence if kind not in c.provided_evidence]}
                for c in pending
            ],
        }
        payload = {
            "messages": [
                {"role": "system", "content": (
                    "Organiza el informe. Ordena los hallazgos abiertos críticos primero, "
                    "después por especialidad y evidencia pendiente. Ordena los controles pendientes "
                    "por severidad y evidencia faltante. Devuelve todos y solo los identificadores "
                    "de cada lista, sin duplicar ni inventar hechos. Los estados y la decisión humana "
                    "se mantienen en el backend."
                )},
                {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
            ],
            "format": OrderReply.model_json_schema(),
        }
        try:
            raw = await self.foundry.complete("report", payload, timeout=6, max_output_tokens=1800)
            reply = OrderReply.model_validate_json(raw)
            if not _permutation(reply.ordered_observation_ids, local_ids) or not _permutation(reply.ordered_pending_ids, local_pending):
                return fallback
        except (ValueError, TypeError):
            return fallback

        # A model may rank items of the same priority, but cannot demote critical/open findings.
        observation_rank = {item: idx for idx, item in enumerate(reply.ordered_observation_ids)}
        pending_rank = {item: idx for idx, item in enumerate(reply.ordered_pending_ids)}
        return ReportOrganization(
            engine="AZURE_FOUNDRY",
            agent_version=self.foundry.agent_label("report"),
            ordered_observation_ids=[o.observation_id for o in sorted(observations, key=lambda o: (
                o.status == "VERIFIED_CLOSED", o.severity != "CRITICAL", observation_rank[o.observation_id]
            ))],
            ordered_pending_ids=[c.instance_id for c in sorted(pending, key=lambda c: (
                c.severity != "CRITICAL", pending_rank[c.instance_id]
            ))],
        )
