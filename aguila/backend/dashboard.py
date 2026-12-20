"""Agregador de métricas ejecutivas para el Dashboard del Jefe de Obra."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from aguila.backend.storage import AguilaV2Storage
from aguila.domain.loaders import match_contract_for_specialty
from aguila.domain.models import (
    ContractsConfig,
    InspectionProtocolsConfig,
    InspectionReportVersion,
    InspectionSession,
    ObservationRecord,
    SessionMetrics,
)
from aguila.domain.scoring import SubcontractorReliabilityScorer
from aguila.domain.session_engine import compute_session_metrics


def _parse_iso_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def classify_sla(obs: ObservationRecord, now_dt: datetime) -> dict[str, Any]:
    """Evalúa el estado del plazo SLA para una observación."""
    created = _parse_iso_utc(obs.created_at)
    if obs.status == "VERIFIED_CLOSED":
        closed = _parse_iso_utc(obs.closed_at) if obs.closed_at else now_dt
        elapsed = round(max(0.0, (closed - created).total_seconds() / 3600.0), 1)
        return {
            "sla_state": "CLOSED",
            "elapsed_hours": elapsed,
            "remaining_hours": None,
        }

    elapsed = round(max(0.0, (now_dt - created).total_seconds() / 3600.0), 1)
    if obs.sla_hours <= 0:
        return {
            "sla_state": "NO_SLA",
            "elapsed_hours": elapsed,
            "remaining_hours": None,
        }

    remaining = round(obs.sla_hours - elapsed, 1)
    due_soon_threshold = max(4.0, obs.sla_hours * 0.25)
    if remaining < 0:
        sla_state = "OVERDUE"
    elif remaining <= due_soon_threshold:
        sla_state = "DUE_SOON"
    else:
        sla_state = "ON_TRACK"
    return {
        "sla_state": sla_state,
        "elapsed_hours": elapsed,
        "remaining_hours": remaining,
    }


def _room_name(room_code: str, room_label: str | None, protocols: InspectionProtocolsConfig | None) -> str:
    if room_label:
        return room_label
    if protocols and room_code in protocols.rooms:
        return protocols.rooms[room_code].room_name
    return room_code.replace("_", " ").title()


def _step_title(step_code: str, room_code: str, protocols: InspectionProtocolsConfig | None) -> str:
    if protocols and room_code in protocols.rooms:
        for step in protocols.rooms[room_code].steps:
            if step.step_code == step_code:
                return step.title
    return step_code.replace("_", " ").title()


def build_manager_dashboard(
    *,
    storage: AguilaV2Storage,
    protocols: InspectionProtocolsConfig | None,
    contracts: ContractsConfig | None,
    site_id: str | None,
    include_seed: bool,
    telegram_status: dict[str, Any],
    now_dt: datetime | None = None,
) -> dict[str, Any]:
    """Consolida KPIs de obra, semáforo de entregas, SLA y desempeño contractual."""
    ref_now = now_dt or datetime.now(timezone.utc)

    all_sessions = storage.list_sessions()
    site_sessions = [s for s in all_sessions if site_id is None or s.site_id == site_id]
    site_session_ids = {s.session_id for s in site_sessions}

    all_reports = storage.list_reports()
    site_reports: list[InspectionReportVersion] = [
        r for r in all_reports if site_id is None or r.site_id == site_id
    ]
    latest_report_by_session: dict[str, InspectionReportVersion] = {}
    for rep in site_reports:
        prev = latest_report_by_session.get(rep.session_id)
        if prev is None or rep.version_no > prev.version_no:
            latest_report_by_session[rep.session_id] = rep

    raw_obs = storage.list_observations(include_seed=include_seed)
    filtered_obs: list[ObservationRecord] = []
    for obs in raw_obs:
        if obs.origin == "SEED_SYNTHETIC":
            if include_seed:
                filtered_obs.append(obs)
            continue
        if site_id is None:
            filtered_obs.append(obs)
        elif obs.session_id:
            if obs.session_id in site_session_ids:
                filtered_obs.append(obs)
        elif obs.site_id in (site_id, None):
            filtered_obs.append(obs)

    latest_session_by_unit: dict[str, tuple[InspectionSession, SessionMetrics]] = {}
    for ses in site_sessions:
        if ses.unit_id not in latest_session_by_unit:
            ctrls = storage.list_control_instances(ses.session_id)
            latest_session_by_unit[ses.unit_id] = (ses, compute_session_metrics(ctrls))

    obs_by_unit: dict[str, list[ObservationRecord]] = defaultdict(list)
    for obs in filtered_obs:
        obs_by_unit[obs.unit_id].append(obs)

    all_unit_ids = sorted(set(latest_session_by_unit.keys()) | set(obs_by_unit.keys()))

    sla_map: dict[str, dict[str, Any]] = {}
    sla_breakdown = {"on_track": 0, "due_soon": 0, "overdue": 0, "no_sla": 0}
    for obs in filtered_obs:
        sla_info = classify_sla(obs, ref_now)
        sla_map[obs.observation_id] = sla_info
        st = sla_info["sla_state"]
        if st == "OVERDUE":
            sla_breakdown["overdue"] += 1
        elif st == "DUE_SOON":
            sla_breakdown["due_soon"] += 1
        elif st == "ON_TRACK":
            sla_breakdown["on_track"] += 1
        elif st == "NO_SLA":
            sla_breakdown["no_sla"] += 1

    unit_cards: list[dict[str, Any]] = []
    for unit_id in all_unit_ids:
        u_obs = obs_by_unit.get(unit_id, [])
        open_obs = [o for o in u_obs if o.status != "VERIFIED_CLOSED"]
        open_crit = [o for o in open_obs if o.severity == "CRITICAL"]
        awaiting = [o for o in open_obs if o.review_status == "CLOSURE_EVIDENCE_ATTACHED"]
        overdue_u = [o for o in open_obs if sla_map[o.observation_id]["sla_state"] == "OVERDUE"]
        handover = "BLOCKED_FOR_HANDOVER" if open_crit else "READY_FOR_HANDOVER"

        ses_pair = latest_session_by_unit.get(unit_id)
        ses = ses_pair[0] if ses_pair else None
        met = ses_pair[1] if ses_pair else None
        rep = latest_report_by_session.get(ses.session_id) if ses else None

        origins = {o.origin for o in u_obs}
        if ses is not None:
            origins.add("FIELD_INSPECTION")
        if origins == {"SEED_SYNTHETIC"}:
            unit_origin = "SEED_SYNTHETIC"
        elif "SEED_SYNTHETIC" in origins:
            unit_origin = "MIXED"
        else:
            unit_origin = "FIELD_INSPECTION"

        unit_cards.append(
            {
                "unit_id": unit_id,
                "handover_status": handover,
                "open_observations": len(open_obs),
                "open_critical": len(open_crit),
                "awaiting_validation": len(awaiting),
                "overdue_sla": len(overdue_u),
                "completeness_pct": met.completeness_pct if met else None,
                "completeness_label": met.completeness_label if met else "Sin visita",
                "compliance_pct": met.compliance_pct if met else None,
                "compliance_label": met.compliance_label if met else "Sin base",
                "latest_session_id": ses.session_id if ses else None,
                "latest_session_status": ses.status if ses else None,
                "latest_inspector_id": ses.inspector_id if ses else None,
                "latest_updated_at": ses.updated_at if ses else (u_obs[0].created_at if u_obs else None),
                "latest_report_id": rep.report_id if rep else None,
                "latest_report_version": rep.version_no if rep else None,
                "latest_report_state": rep.report_state if rep else None,
                "blocking_summaries": [
                    (o.inspector_note or o.summary) for o in open_crit[:3]
                ],
                "origin": unit_origin,
            }
        )

    unit_cards.sort(
        key=lambda u: (
            u["handover_status"] != "BLOCKED_FOR_HANDOVER",
            -u["overdue_sla"],
            -u["open_observations"],
            u["unit_id"],
        )
    )

    spec_stats: dict[str, dict[str, Any]] = {}
    if protocols:
        for room in protocols.rooms.values():
            for step in room.steps:
                spec_stats.setdefault(
                    step.specialty,
                    {
                        "specialty": step.specialty,
                        "open_count": 0,
                        "critical_count": 0,
                        "awaiting_validation_count": 0,
                        "overdue_count": 0,
                        "closed_count": 0,
                    },
                )
    for obs in filtered_obs:
        bucket = spec_stats.setdefault(
            obs.specialty,
            {
                "specialty": obs.specialty,
                "open_count": 0,
                "critical_count": 0,
                "awaiting_validation_count": 0,
                "overdue_count": 0,
                "closed_count": 0,
            },
        )
        if obs.status == "VERIFIED_CLOSED":
            bucket["closed_count"] += 1
        else:
            bucket["open_count"] += 1
            if obs.severity == "CRITICAL":
                bucket["critical_count"] += 1
            if obs.review_status == "CLOSURE_EVIDENCE_ATTACHED":
                bucket["awaiting_validation_count"] += 1
            if sla_map[obs.observation_id]["sla_state"] == "OVERDUE":
                bucket["overdue_count"] += 1

    by_specialty = sorted(
        spec_stats.values(),
        key=lambda s: (-s["open_count"], -s["critical_count"], s["specialty"]),
    )

    open_all = [o for o in filtered_obs if o.status != "VERIFIED_CLOSED"]
    priority_sorted = sorted(
        open_all,
        key=lambda o: (
            o.review_status != "CLOSURE_EVIDENCE_ATTACHED",
            sla_map[o.observation_id]["sla_state"] != "OVERDUE",
            o.severity != "CRITICAL",
            sla_map[o.observation_id]["remaining_hours"]
            if sla_map[o.observation_id]["remaining_hours"] is not None
            else 99999.0,
            o.created_at,
        ),
    )
    priority_actions = [
        {
            **o.model_dump(),
            **sla_map[o.observation_id],
            "room_name": _room_name(o.room_code, o.room_label, protocols),
            "step_title": _step_title(o.step_code, o.room_code, protocols),
        }
        for o in priority_sorted[:20]
    ]

    # Scorecards coherentes con el filtro include_seed
    scorecards_list: list[dict[str, Any]] = []
    total_retention = 0
    if contracts is not None:
        if include_seed:
            grouped_units = storage.list_inspected_units_by_subcontractor()
        else:
            grouped_units = defaultdict(set)
            for ses in site_sessions:
                for ctrl in storage.list_control_instances(ses.session_id):
                    if ctrl.control_state in ("CONFORMANT", "OBSERVED"):
                        matched = match_contract_for_specialty(contracts, ctrl.specialty)
                        if matched is not None:
                            grouped_units[matched.subcontractor_id].add(ses.unit_id)
            for obs in filtered_obs:
                if obs.subcontractor_id:
                    grouped_units[obs.subcontractor_id].add(obs.unit_id)

        scorer = SubcontractorReliabilityScorer()
        for contract in contracts.contracts:
            card = scorer.evaluate(
                contract=contract,
                inspected_units=grouped_units.get(contract.subcontractor_id, set()),
                observations=filtered_obs,
                now_dt=ref_now,
            )
            scorecards_list.append(card.model_dump())
            total_retention += card.suggested_retention_clp

    assignments = storage.list_site_assignments()
    if site_id is not None:
        assignments = [a for a in assignments if a.site_id == site_id]
    active_assignment = assignments[0] if assignments else None
    site_name = (
        active_assignment.site_name
        if active_assignment
        else (protocols.project_name if protocols else (site_id or "Obra"))
    )

    kpis = {
        "total_units": len(unit_cards),
        "ready_units": sum(1 for u in unit_cards if u["handover_status"] == "READY_FOR_HANDOVER"),
        "blocked_units": sum(1 for u in unit_cards if u["handover_status"] == "BLOCKED_FOR_HANDOVER"),
        "open_observations": len(open_all),
        "open_critical": sum(1 for o in open_all if o.severity == "CRITICAL"),
        "awaiting_human_validation": sum(
            1 for o in open_all if o.review_status == "CLOSURE_EVIDENCE_ATTACHED"
        ),
        "pending_review_only": sum(
            1 for o in open_all if o.review_status == "PENDING_REVIEW"
        ),
        "reopened_count": sum(1 for o in open_all if o.review_status == "REOPENED"),
        "overdue_sla": sla_breakdown["overdue"],
        "due_soon_sla": sla_breakdown["due_soon"],
        "closed_verified": sum(1 for o in filtered_obs if o.status == "VERIFIED_CLOSED"),
        "total_sessions": len(site_sessions),
        "completed_sessions": sum(1 for s in site_sessions if s.status == "COMPLETED"),
        "partial_sessions": sum(1 for s in site_sessions if s.status == "PARTIAL_SUBMITTED"),
        "total_reports": len(site_reports),
        "reports_sent_telegram": sum(1 for r in site_reports if r.delivery_status == "ALERT_SENT"),
    }

    return {
        "generated_at": ref_now.isoformat(),
        "site_id": site_id,
        "site_name": site_name,
        "include_seed": include_seed,
        "site_assignment": active_assignment.model_dump() if active_assignment else None,
        "telegram_status": telegram_status,
        "kpis": kpis,
        "sla_breakdown": sla_breakdown,
        "unit_cards": unit_cards,
        "by_specialty": by_specialty,
        "priority_actions": priority_actions,
        "recent_reports": [r.public_payload() for r in site_reports[:20]],
        "scorecards": scorecards_list,
        "total_suggested_retention_clp": total_retention,
        "scope_note": (
            "Las métricas de cobertura por unidad reflejan únicamente los recintos evaluados en cada visita; "
            "ninguna indicación automática cierra hallazgos ni aplica retenciones sin decisión humana."
        ),
    }
