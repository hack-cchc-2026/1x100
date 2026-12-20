"""Motor determinista de sesiones, cobertura, cumplimiento y detección de omisiones (Rev. 3)."""

from __future__ import annotations

from collections.abc import Iterable

from aguila.domain.models import (
    ControlInstance,
    EvidenceKind,
    InspectionStepDefinition,
    SessionMetrics,
)


def compute_session_metrics(instances: Iterable[ControlInstance]) -> SessionMetrics:
    """Calcula las métricas exactas de Revisión 3 §3 sobre instancias congeladas.

    - ``A`` = controles aplicables (excluye únicamente ``NOT_APPLICABLE``).
    - ``C`` = ``CONFORMANT`` · ``O`` = ``OBSERVED`` · ``E = C + O`` · ``P = A - E``.
    - Valida invariante ``A == C + O + P``.
    - Si el denominador es cero retorna ``"Sin base de cálculo"``.
    """
    items = list(instances)
    na_count = sum(1 for i in items if not i.is_applicable or i.control_state == "NOT_APPLICABLE")
    applicable = [i for i in items if i.is_applicable and i.control_state != "NOT_APPLICABLE"]
    a_count = len(applicable)
    c_count = sum(1 for i in applicable if i.control_state == "CONFORMANT")
    o_count = sum(1 for i in applicable if i.control_state == "OBSERVED")
    e_count = c_count + o_count
    p_count = a_count - e_count
    if a_count != c_count + o_count + p_count or p_count < 0:
        raise ValueError(
            f"Invariante violado: A={a_count}, C={c_count}, O={o_count}, P={p_count}"
        )

    if a_count == 0:
        comp_pct: float | None = None
        comp_label = "Sin base de cálculo"
    else:
        comp_pct = round(100.0 * e_count / a_count, 1)
        comp_label = f"{comp_pct:.1f}%".replace(".", ",")

    if e_count == 0:
        ok_pct: float | None = None
        ok_label = "Sin base de cálculo"
    else:
        ok_pct = round(100.0 * c_count / e_count, 1)
        ok_label = f"{ok_pct:.1f}%".replace(".", ",")

    return SessionMetrics(
        applicable_a=a_count,
        not_applicable_na=na_count,
        conformant_c=c_count,
        observed_o=o_count,
        evaluated_e=e_count,
        pending_p=p_count,
        completeness_pct=comp_pct,
        completeness_label=comp_label,
        compliance_pct=ok_pct,
        compliance_label=ok_label,
    )


def consolidate_session_metrics(groups: Iterable[Iterable[ControlInstance]]) -> SessionMetrics:
    """Consolida métricas sumando numeradores y denominadores por instancia única."""
    seen: dict[str, ControlInstance] = {}
    for group in groups:
        for inst in group:
            seen[inst.instance_id] = inst
    return compute_session_metrics(seen.values())


def select_next_control(instances: Iterable[ControlInstance]) -> ControlInstance | None:
    """Avanza solo por controles sin visitar. Los demás se retoman desde el resumen."""
    return min(
        (i for i in instances if i.is_applicable and i.control_state == "PENDING"),
        key=lambda i: (i.room_index, i.room_code, i.step_order, i.step_code),
        default=None,
    )


def list_omitted_controls(instances: Iterable[ControlInstance]) -> list[dict[str, object]]:
    """Lista controles aplicables aún no completados con su motivo."""
    omitted: list[dict[str, object]] = []
    for inst in sorted(instances, key=lambda i: (i.room_index, i.room_code, i.step_order, i.step_code)):
        if not inst.is_applicable or inst.control_state in ("CONFORMANT", "OBSERVED", "NOT_APPLICABLE"):
            continue
        if inst.control_state == "DEFERRED":
            reason = inst.deferred_reason or "Postergado por el inspector sin detalle."
        elif inst.requires_recapture or inst.visual_validation_status == "rejected_evidence":
            reason = "Evidencia visual rechazada; requiere recaptura."
        elif inst.control_state == "INCOMPLETE":
            missing = [e for e in inst.required_evidence if e not in inst.provided_evidence]
            reason = f"Evidencia obligatoria pendiente: {', '.join(missing) or 'verificar captura'}."
        else:
            reason = "Sin ejecutar durante la visita."
        omitted.append(
            {
                "instance_id": inst.instance_id,
                "room_code": inst.room_code,
                "room_label": inst.room_label,
                "step_code": inst.step_code,
                "title": inst.title,
                "control_state": inst.control_state,
                "missing_evidence": [
                    e for e in inst.required_evidence if e not in inst.provided_evidence
                ],
                "reason": reason,
            }
        )
    return omitted


def missing_evidence_prompt(
    step: InspectionStepDefinition,
    provided_kinds: set[EvidenceKind],
) -> tuple[list[EvidenceKind], str | None]:
    """Determina evidencia obligatoria faltante y redacta el mensaje guiado exacto."""
    missing = [e for e in step.required_evidence if e not in provided_kinds]
    if not missing:
        return [], None
    if step.step_code == "CERAMICA_ADHERENCIA" and "AUDIO_TAP" in provided_kinds and "PHOTO" in missing:
        return (
            missing,
            "Ya guardé el audio. Falta la foto del paño. ¿La tomamos ahora o dejamos este punto pendiente?",
        )
    labels = {
        "AUDIO_TAP": "la grabación acústica de 5 segundos",
        "PHOTO": "la foto nítida del elemento",
        "PHYSICAL_CONFIRM": "la confirmación de la prueba física",
    }
    saved = ", ".join(labels[k] for k in step.required_evidence if k in provided_kinds)
    needed = ", ".join(labels[k] for k in missing)
    prefix = f"Ya guardé {saved}. " if saved else ""
    return missing, f"{prefix}Falta {needed}. ¿La completamos ahora o dejamos este punto pendiente?"
