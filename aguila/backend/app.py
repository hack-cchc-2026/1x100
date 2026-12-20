"""Aplicación FastAPI de Águila 2.0 (Revisión 3: Sesiones, Controles y Bandeja Encargado)."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import (
    FastAPI,
    BackgroundTasks,
    File,
    Form,
    Header,
    Depends,
    HTTPException,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from aguila.backend.security import SecurityMiddleware, read_upload, read_photo, MAX_AUDIO_BYTES
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from aguila.backend.access import DEMO_SITE_ID, DemoIsolationMiddleware, IdentityResolver, install_access

from aguila.backend.agent import ConversationalAgentService
from aguila.backend.foundry import FoundryClient
from aguila.backend.report_agent import ReportAgentService
from aguila.backend.dashboard import build_manager_dashboard
from aguila.backend.visual_evidence import VisualEvidenceService, build_alignment_payload, check_chat_photo, clean_image, unavailable
from aguila.domain.visual_policy import normative_blockers
from aguila.backend.remediation_agent import RemediationAgentService
from aguila.backend.notifier import (
    NotificationChannel,
    NotificationResult,
    OutboxDispatcher,
    SimulatedTelegramChannel,
    TelegramHttpChannel,
)
from aguila.backend.normativa import build_normativa_router
from aguila.backend.telegram_brief import proposal_document
from aguila.backend.report_renderer import RenderedReportBundle, build_report_bundle
from aguila.backend.reporting import ReceptionReportBuilder
from aguila.backend.storage import AguilaV2Storage
from aguila.domain.acoustic import TAP_REPORT_NOTICE, analyze_ceramic_tap_wav, build_tap_check
from aguila.domain.analyzer import DeterministicOfflineAnalyzer, VlmAnalyzer
from aguila.domain.evidence import EvidenceVault, evaluate_photo_quality
from aguila.domain.remediation import (
    RemediationDecision,
    RemediationPlanner,
    load_playbooks,
)
from aguila.domain.loaders import (
    find_step,
    load_inspection_protocols,
    load_subcontractor_contracts,
    match_contract_for_specialty,
)
from aguila.domain.models import (
    AcousticClassification,
    LocalComparison,
    TapDecision,
    ContractsConfig,
    ControlAttempt,
    ControlInstance,
    ControlState,
    DeliveryStatus,
    EvidenceKind,
    HumanReviewDecision,
    InspectionProtocolsConfig,
    InspectionPlan,
    InspectionReportVersion,
    ReportRenderSnapshot,
    InspectionSession,
    ObservationRecord,
    NormativeReviewDecision,
    ObservationStatus,
    ReportState,
    VisualValidationStatus,
    SiteAssignment,
)
from aguila.domain.normativa_catalog import NormativeCatalog
from aguila.domain.obra_contexto import ObraContexto, load_obra
from aguila.domain.normative_checks import (
    evaluate_step as evaluate_normative_step,
    exam_envelope,
    load_normative_checks,
    missing_rules,
    parse_rule_inputs,
    step_check_catalog,
    summarize as summarize_normative,
)
from aguila.domain.scoring import SubcontractorReliabilityScorer
from aguila.domain.session_engine import (
    compute_session_metrics,
    list_omitted_controls,
    missing_evidence_prompt,
    select_next_control,
)

SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{4,100}$")
AUTHORIZED_REVIEW_ROLES = {"QUALITY_LEAD", "SITE_MANAGER", "ADMIN"}
DEFAULT_SITE_ID = "OBRA-LOS-CASTANOS"
MAX_PHOTOS_PER_TURN = 4


@dataclass(frozen=True)
class AppSettings:
    """Configuración inyectable de Águila 2.0."""

    db_path: Path = Path("data/aguila_v2.db")
    evidence_dir: Path = Path("data/evidence")
    protocols_path: Path = Path("config/inspection_protocols.yaml")
    contracts_path: Path = Path("config/subcontractor_contracts.yaml")
    normative_checks_path: Path = Path("config/normative_checks.yaml")
    playbooks_path: Path = Path("config/remediation_playbooks.yaml")
    # Obra de la demo (Gantt y presupuesto ficticios de la Hack 2026 CChC). Opcional.
    obra_path: Path = Path("config/obra_demo.yaml")
    seed_fixture_path: Path = Path("data/fixtures/seed_inspections.json")
    frontend_dist_dir: Path = Path("frontend/dist")
    offline_mode: bool = True
    seed_on_startup: bool = True
    development: bool = False
    # Atajos de acceso para la demo (AGUILA_DEMO_LOGIN=true). Apagado por defecto.
    demo_login: bool = False
    # Solo para la muestra local aislada. No se carga desde la API ni el entorno.
    demo_at: datetime | None = None
    site_id: str = DEFAULT_SITE_ID
    db_engine: str = "sqlite"
    database_url: str = field(default="", repr=False)
    telegram_dry_run: bool = True
    telegram_bot_token: str = field(default="", repr=False)
    telegram_chat_id: str = ""
    public_url: str = ""

    @classmethod
    def from_env(cls) -> "AppSettings":
        return cls(
            db_engine=os.getenv("AGUILA_DB_ENGINE", "sqlite").strip().lower(),
            database_url=os.getenv("AGUILA_DATABASE_URL", ""),
            db_path=Path(os.getenv("AGUILA_DB_PATH", "data/aguila_v2.db")),
            evidence_dir=Path(os.getenv("AGUILA_EVIDENCE_DIR", "data/evidence")),
            protocols_path=Path(
                os.getenv("AGUILA_PROTOCOLS_PATH", "config/inspection_protocols.yaml")
            ),
            contracts_path=Path(
                os.getenv("AGUILA_CONTRACTS_PATH", "config/subcontractor_contracts.yaml")
            ),
            normative_checks_path=Path(
                os.getenv("AGUILA_NORMATIVE_CHECKS_PATH", "config/normative_checks.yaml")
            ),
            playbooks_path=Path(
                os.getenv("AGUILA_PLAYBOOKS_PATH", "config/remediation_playbooks.yaml")
            ),
            obra_path=Path(os.getenv("AGUILA_OBRA_PATH", "config/obra_demo.yaml")),
            seed_fixture_path=Path(
                os.getenv("AGUILA_SEED_FIXTURE_PATH", "data/fixtures/seed_inspections.json")
            ),
            frontend_dist_dir=Path(os.getenv("AGUILA_FRONTEND_DIST", "frontend/dist")),
            offline_mode=os.getenv("AGUILA_OFFLINE_MODE", "true").lower() == "true",
            development=os.getenv("AGUILA_ENV") == "development",
            demo_login=(
                os.getenv("AGUILA_DEMO_LOGIN")
                if os.getenv("AGUILA_DEMO_LOGIN") is not None
                else os.getenv("AGUILA_DEMO_LOGIN_ENABLED", "false")
            ).strip().lower() == "true",
            site_id=os.getenv("AGUILA_SITE_ID", DEFAULT_SITE_ID),
            telegram_dry_run=os.getenv("TELEGRAM_DRY_RUN", "true").lower() == "true",
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
            public_url=os.getenv("AGUILA_PUBLIC_URL", "").strip().rstrip("/"),
        )


class _WebSocketHub:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    async def broadcast(self, message: dict[str, Any]) -> None:
        stale: list[WebSocket] = []
        raw = json.dumps(message, ensure_ascii=False)
        for ws in list(self._clients):
            try:
                await asyncio.wait_for(ws.send_text(raw), timeout=0.5)
            except Exception:  # noqa: BLE001 — un cliente lento nunca bloquea
                stale.append(ws)
        for ws in stale:
            self._clients.discard(ws)


class CreateSessionRequest(BaseModel):
    """Solicitud para abrir una sesión congelando controles esperados."""

    session_id: str | None = None
    plan: InspectionPlan | None = None
    site_id: str = DEFAULT_SITE_ID
    unit_id: str = Field(min_length=1)
    room_codes: list[str] | None = None
    room_code: str | None = None
    inspector_id: str = Field(default="inspector_terreno", min_length=1)


class CreateReportRequest(BaseModel):
    """Opciones de emisión de informe versionado."""

    op_id: str | None = Field(default=None, min_length=1, max_length=160)
    allow_partial: bool = True
    actor_id: str = Field(default="inspector_terreno", min_length=1)


class RemediationChoiceRequest(BaseModel):
    """Elección humana de una solución propuesta por el agente."""

    option_id: str = Field(min_length=1, max_length=80)
    actor_id: str = Field(min_length=1, max_length=120)
    actor_role: str = Field(min_length=1, max_length=40)
    rationale: str = Field(default="", max_length=500)
    start_at: datetime | None = None


class ReceptionReportRequest(BaseModel):
    unit_id: str | None = None


def create_app(
    settings: AppSettings | None = None,
    notification_channel: NotificationChannel | None = None,
    analyzer: VlmAnalyzer | None = None,
    *,
    _parent_identify: IdentityResolver | None = None,
) -> FastAPI:
    """Construye la aplicación FastAPI modular de Águila 2.0 (Rev. 3)."""
    cfg = settings or AppSettings.from_env()
    demo_site = cfg.site_id == DEMO_SITE_ID
    if demo_site:
        defaults = AppSettings()
        cfg = replace(
            cfg, db_engine="sqlite", database_url="", telegram_dry_run=True,
            telegram_bot_token="", telegram_chat_id="", seed_on_startup=False,
            protocols_path=defaults.protocols_path, contracts_path=defaults.contracts_path,
            normative_checks_path=defaults.normative_checks_path, playbooks_path=defaults.playbooks_path,
            obra_path=defaults.obra_path,
        )

    def remediation_now() -> datetime:
        if cfg.development and cfg.demo_at is not None:
            return cfg.demo_at
        return datetime.now(timezone.utc)

    proto_res = load_inspection_protocols(cfg.protocols_path)
    contracts_res = load_subcontractor_contracts(cfg.contracts_path)

    protocols: InspectionProtocolsConfig | None = proto_res.value
    contracts: ContractsConfig | None = contracts_res.value

    max_snapshot = protocols.globals.max_snapshot_bytes if protocols else 153_600
    # Una base y un directorio por obra en modo autenticado. Nunca mezclar con la demo.
    if not SAFE_ID_RE.fullmatch(cfg.site_id):
        raise ValueError("AGUILA_SITE_ID inválido")
    db_path, evidence_dir = cfg.db_path, cfg.evidence_dir
    if not cfg.development or demo_site:
        scope = hashlib.sha256(cfg.site_id.encode()).hexdigest()
        db_path = db_path.parent / "sites" / scope / db_path.name
        evidence_dir = evidence_dir / scope
        if protocols and demo_site:
            assignment = protocols.site_assignments.get(DEFAULT_SITE_ID)
            protocols = protocols.model_copy(update={"site_assignments": {
                DEMO_SITE_ID: assignment.model_copy(update={"site_id": DEMO_SITE_ID})
            } if assignment else {}})
        elif protocols:
            protocols = protocols.model_copy(update={"site_assignments": {
                k: a for k, a in protocols.site_assignments.items() if a.site_id == cfg.site_id
            }})
    storage = AguilaV2Storage(
        db_path, engine=cfg.db_engine, dsn=cfg.database_url,
        scope=("demo:" if cfg.development else "site:") + cfg.site_id,
    )
    vault = EvidenceVault(evidence_dir, max_bytes=max_snapshot)

    if protocols is not None:
        for assignment in protocols.site_assignments.values():
            if storage.get_site_assignment(assignment.site_id) is None:
                storage.upsert_site_assignment(assignment)

    if cfg.development and cfg.seed_on_startup:
        storage.seed_from_fixture(cfg.seed_fixture_path)

    channel: NotificationChannel
    if demo_site:
        channel = SimulatedTelegramChannel(mode="ok")
    elif notification_channel is not None:
        channel = notification_channel
    elif (
        not cfg.offline_mode
        and not cfg.telegram_dry_run
        and cfg.telegram_bot_token
        and cfg.telegram_chat_id
    ):
        channel = TelegramHttpChannel(
            bot_token=cfg.telegram_bot_token,
            chat_id=cfg.telegram_chat_id,
            dry_run=cfg.telegram_dry_run,
            offline_mode=cfg.offline_mode,
            public_url=cfg.public_url,
        )
    else:
        channel = SimulatedTelegramChannel(mode="offline" if cfg.offline_mode else "ok")
    dispatcher = OutboxDispatcher(
        storage=storage,
        channel=channel,
        offline_mode=cfg.offline_mode,
    )
    demo_dispatcher = OutboxDispatcher(
        storage=storage,
        channel=SimulatedTelegramChannel(mode="ok"),
        offline_mode=False,
    )
    vlm_analyzer: VlmAnalyzer = analyzer or DeterministicOfflineAnalyzer()
    foundry = FoundryClient.from_env()
    visual_service = VisualEvidenceService(foundry=foundry)
    report_agent = ReportAgentService(foundry)
    scorer = SubcontractorReliabilityScorer()
    normative_catalog = NormativeCatalog.from_migrations_dir(Path("supabase/migrations"))
    agent_service = ConversationalAgentService(catalog=normative_catalog, foundry=foundry)
    # Entrecruce normativo por paso: si falta o es inválido, la inspección sigue sin él.
    checks_res = load_normative_checks(cfg.normative_checks_path)
    normative_checks_cfg = checks_res.value
    normative_errors = list(checks_res.errors)
    if normative_checks_cfg is not None:
        absent = missing_rules(normative_checks_cfg, normative_catalog)
        if absent:
            normative_errors.append(f"Reglas del entrecruce sin catálogo: {', '.join(absent)}")
    checks_version = normative_checks_cfg.checks_version if normative_checks_cfg else None
    # Obra de la demo: si falta o es inválida, el agente sigue sin contexto de Gantt.
    obra_cfg = None
    obra_error: str | None = None
    if cfg.obra_path.is_file():
        try:
            obra_cfg = load_obra(cfg.obra_path)
        except ValueError as exc:
            obra_error = str(exc)
    remediation_service = RemediationAgentService(
        RemediationPlanner(
            load_playbooks(cfg.playbooks_path),
            obra=ObraContexto(obra_cfg) if obra_cfg else None,
            # Demo: fines de semana cuentan como día hábil. Despliegue real: jornada del YAML.
            demo_dias_habiles=cfg.development
            and os.getenv("AGUILA_DEMO_DIAS_HABILES", "true").lower() == "true",
        ), foundry=foundry,
    )
    hub = _WebSocketHub()
    active_report_dispatches: set[str] = set()

    app = FastAPI(
        title="Águila 2.0 API Core (Rev. 3)", version="2.1.0", debug=False,
        docs_url="/docs" if cfg.development else None,
        redoc_url="/redoc" if cfg.development else None,
        openapi_url="/openapi.json" if cfg.development else None,
    )
    identify = install_access(app, cfg.development, cfg.site_id, cfg.demo_login,
                              parent_identify=_parent_identify)

    def trusted_role(request: Request, x_actor_role: str | None = Header(default=None)):
        return x_actor_role if cfg.development else request.state.account["role"]

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if cfg.development else [],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    if cfg.demo_login and not cfg.development and not demo_site:
        demo_app = create_app(
            replace(cfg, site_id=DEMO_SITE_ID, demo_login=False), analyzer=analyzer,
            _parent_identify=identify,
        )
        app.state.demo_app = demo_app
        app.add_middleware(DemoIsolationMiddleware, demo_app=demo_app, identify=identify)
    app.add_middleware(SecurityMiddleware)

    if not cfg.development:
        @app.exception_handler(RequestValidationError)
        async def validation_error(request: Request, exc: RequestValidationError):
            return JSONResponse(status_code=422, content={"detail": [
                {"loc": list(error["loc"]), "type": error["type"], "msg": "Dato inválido."}
                for error in exc.errors()
            ]})

    def public_observation(payload: dict | None, request: Request) -> dict | None:
        if payload is not None and not cfg.development and request.state.account["role"] == "INSPECTOR":
            return {**payload, "remediation_decision": None}
        return payload

    def _is_demo_request(req: Request | None) -> bool:
        if demo_site:
            return True
        if req is None or cfg.development:
            return False
        return bool(getattr(req.state, "account", {}).get("demo"))

    app.state.settings = cfg
    app.state.storage = storage
    app.state.dispatcher = dispatcher
    app.state.vault = vault
    # Catálogo normativo OGUC: solo lectura, separado del flujo de terminaciones.
    app.include_router(build_normativa_router())

    def _require_protocols() -> InspectionProtocolsConfig:
        if not proto_res.is_valid or protocols is None:
            raise HTTPException(status_code=503, detail="Configuración de protocolos no disponible.")
        return protocols

    def _require_contracts() -> ContractsConfig:
        if not contracts_res.is_valid or contracts is None:
            raise HTTPException(status_code=503, detail="Configuración de contratos no disponible.")
        return contracts

    def _build_session_snapshot(session_id: str, request: Request) -> dict[str, Any]:
        session = storage.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Sesión no encontrada.")
        controls = storage.list_control_instances(session_id)
        metrics = compute_session_metrics(controls)
        next_ctrl = select_next_control(controls)
        omitted = list_omitted_controls(controls)
        observations = storage.list_observations(session_id=session_id, include_seed=False)
        reports = storage.list_reports(session_id=session_id)
        assignment = storage.get_site_assignment(session.site_id)
        return {
            "session": session.model_dump(),
            "site_assignment": assignment.model_dump() if assignment else None,
            "recipient_warning": None if assignment else "Falta asignar encargado",
            "metrics": metrics.model_dump(),
            "next_control": next_ctrl.model_dump() if next_ctrl else None,
            "omitted_controls": omitted,
            "controls": [c.model_dump() for c in controls],
            "observations": [public_observation(o.model_dump(), request) for o in observations],
            "reports": [r.public_payload() for r in reports],
        }

    def _telegram_status_summary() -> dict[str, Any]:
        live_enabled = (
            isinstance(channel, TelegramHttpChannel) and channel.is_enabled()
        )
        return {
            "enabled": live_enabled,
            "dry_run": cfg.telegram_dry_run,
            "offline_mode": cfg.offline_mode,
            "has_credentials": bool(cfg.telegram_bot_token and cfg.telegram_chat_id),
            "mode_label": (
                "Telegram conectado"
                if live_enabled
                else ("Modo offline local" if cfg.offline_mode else "Simulación local (dry-run)")
            ),
        }

    def _report_render_snapshot(
        site_id: str, unit_id: str, controls: list[ControlInstance], observations: list[ObservationRecord],
    ) -> ReportRenderSnapshot:
        assignment = storage.get_site_assignment(site_id)
        site_name = (
            assignment.site_name
            if assignment
            else (protocols.project_name if protocols else site_id)
        )
        unit_summaries = storage.list_unit_summaries(unit_filter=unit_id)
        has_open_crit = any(
            o.severity == "CRITICAL" and o.status != "VERIFIED_CLOSED"
            for o in observations
        )
        handover = (
            unit_summaries[0].handover_status
            if unit_summaries and not has_open_crit
            else ("BLOCKED_FOR_HANDOVER" if has_open_crit else "READY_FOR_HANDOVER")
        )
        return ReportRenderSnapshot(
            site_name=site_name, handover_status=handover, controls=controls,
            observations=[o.model_copy(update={"remediation_decision": None}) for o in observations],
        )

    def _build_report_bundle_for(report: InspectionReportVersion) -> RenderedReportBundle:
        snapshot = report.render_snapshot or _report_render_snapshot(
            report.site_id, report.unit_id, storage.list_control_instances(report.session_id),
            storage.list_observations(session_id=report.session_id, include_seed=False),
        )
        return build_report_bundle(
            report=report, site_name=snapshot.site_name, protocols=protocols, contracts=contracts,
            controls=snapshot.controls, observations=snapshot.observations,
            handover_status=snapshot.handover_status, vault=vault,
        )

    def _telegram_destination(report: InspectionReportVersion) -> str | None:
        if not isinstance(channel, TelegramHttpChannel):
            return None
        return hashlib.sha256(json.dumps([
            report.site_id, report.recipient_channel, str(channel.chat_id),
        ]).encode()).hexdigest()

    async def _dispatch_report_via_channel(
        report: InspectionReportVersion,
        *,
        force_send: bool = False,
        demo_mode: bool = False,
    ) -> tuple[InspectionReportVersion, NotificationResult | None]:
        if demo_mode or report.site_id == DEMO_SITE_ID:
            if report.delivery_status != "LOCAL_ONLY" or report.telegram_destination is not None:
                updated = storage.update_report_delivery(report.report_id, "LOCAL_ONLY", None)
                if updated is not None:
                    report = updated
            return report, NotificationResult(
                outcome="OFFLINE_LOCAL",
                error="Modo demo: notificación externa a Telegram simulada localmente.",
            )
        if isinstance(channel, SimulatedTelegramChannel):
            if not force_send:
                return report, None
            bundle = _build_report_bundle_for(report)
            res = channel.send_report(bundle)
            return report, NotificationResult(
                outcome="OFFLINE_LOCAL",
                error="Telegram real deshabilitado (modo simulación / dry-run).",
                latency_ms=res.latency_ms,
            )

        if isinstance(channel, TelegramHttpChannel) and not channel.is_enabled():
            if not force_send:
                return report, None
            return report, NotificationResult(
                outcome="OFFLINE_LOCAL",
                error="Telegram real deshabilitado (revisa TELEGRAM_DRY_RUN, AGUILA_OFFLINE_MODE y credenciales).",
            )

        if not hasattr(channel, "send_report"):
            return report, None
        if not force_send and (cfg.offline_mode or report.recipient_warning is not None):
            return report, None

        bundle = _build_report_bundle_for(report)
        res = await asyncio.to_thread(channel.send_report, bundle)  # type: ignore[attr-defined]
        new_status: DeliveryStatus = report.delivery_status
        if res.outcome == "PROVIDER_ACCEPTED":
            new_status = "ALERT_SENT"
        elif res.outcome == "TIMEOUT_UNCERTAIN":
            new_status = "DELIVERY_UNCERTAIN"
        elif res.outcome == "FAILED":
            new_status = "DELIVERY_FAILED"
        elif res.outcome == "OFFLINE_LOCAL":
            new_status = "LOCAL_ONLY" if report.recipient_warning is None else "PENDING_RECIPIENT"

        destination = _telegram_destination(report) if new_status == "ALERT_SENT" else None
        if new_status != report.delivery_status or report.telegram_destination != destination:
            updated = storage.update_report_delivery(report.report_id, new_status, destination)
            if updated is not None:
                report = updated
        return report, res

    async def _dispatch_created_report(report: InspectionReportVersion) -> None:
        try:
            current = storage.get_report(report.report_id)
            if current is None or current.delivery_status != "PENDING_DISPATCH":
                return
            updated, _ = await _dispatch_report_via_channel(current)
            await hub.broadcast({"type": "report.updated", "report": updated.public_payload()})
        except Exception as exc:
            logging.getLogger("aguila.report").warning("report_dispatch_failed: %s", type(exc).__name__)
            storage.update_report_delivery(report.report_id, "DELIVERY_FAILED")
        finally:
            active_report_dispatches.discard(report.report_id)

    # --- Salud, protocolos y contratos ---

    @app.get("/api/v1/health")
    async def health() -> dict[str, Any]:
        ok = proto_res.is_valid and contracts_res.is_valid
        if not cfg.development:
            return {"status": "ok" if ok else "degraded", "version": "2.1.0"}
        tg_state = _telegram_status_summary()
        return {
            "status": "ok" if ok else "degraded",
            "version": "2.1.0",
            "protocol_version": protocols.protocol_version if protocols else "INVALID",
            "contracts_version": contracts.contracts_version if contracts else "INVALID",
            "notified_channel_default": (
                protocols.globals.notified_channel_default if protocols else None
            ),
            "config_errors": proto_res.errors + contracts_res.errors,
            "normative_checks_errors": normative_errors,
            "obra_demo": (
                {"nombre": obra_cfg.nombre, "fecha_corte": obra_cfg.fecha_corte, "ficticia": obra_cfg.ficticio}
                if obra_cfg
                else None
            ),
            "obra_demo_error": obra_error,
            "external_network": (
                "ONLINE_TELEGRAM"
                if tg_state["enabled"]
                else ("OFFLINE" if dispatcher.offline_mode else "ONLINE_SIMULATED")
            ),
            "telegram_status": tg_state,
            "vlm_mode": (
                "VISUAL_REMOTE_CONFIGURED"
                if visual_service.enabled and visual_service.remote_configured
                else "VISUAL_REMOTE_UNAVAILABLE"
                if visual_service.enabled
                else "OFFLINE_DETERMINISTIC"
            ),
            "outbox_depth": storage.outbox_depth(),
        }

    @app.get("/api/v1/protocols")
    async def get_protocols() -> dict[str, Any]:
        # El entrecruce normativo viaja con los protocolos para quedar disponible offline.
        return {
            **_require_protocols().model_dump(),
            "normative_checks": step_check_catalog(normative_checks_cfg, normative_catalog),
            "normative_exam": exam_envelope(checks_version),
        }

    @app.get("/api/v1/contracts")
    async def get_contracts(
        x_actor_role: str | None = Depends(trusted_role),
    ) -> dict[str, Any]:
        cont = _require_contracts()
        # No exponer montos ni otros contratos al rol inspector.
        if x_actor_role == "INSPECTOR":
            sanitized = [
                {
                    "subcontractor_id": c.subcontractor_id,
                    "company_name": c.company_name,
                    "contract_code": c.contract_code,
                    "specialties": c.specialties,
                    "clause_ref": c.clause_ref,
                }
                for c in cont.contracts
            ]
            return {"contracts_version": cont.contracts_version, "contracts": sanitized}
        return cont.model_dump()

    # --- Asignación de encargado de obra ---

    @app.get("/api/v1/sites/{site_id}/assignment")
    async def get_site_assignment(site_id: str) -> dict[str, Any]:
        assignment = storage.get_site_assignment(site_id)
        if assignment is None:
            return {
                "site_id": site_id,
                "assigned": False,
                "warning": "Falta asignar encargado",
                "assignment": None,
            }
        return {
            "site_id": site_id,
            "assigned": True,
            "warning": None,
            "assignment": assignment.model_dump(),
        }

    @app.put("/api/v1/sites/{site_id}/assignment")
    async def put_site_assignment(
        site_id: str,
        payload: SiteAssignment,
        x_actor_role: str | None = Depends(trusted_role),
    ) -> dict[str, Any]:
        if x_actor_role not in AUTHORIZED_REVIEW_ROLES:
            raise HTTPException(
                status_code=403,
                detail="Solo QUALITY_LEAD o SITE_MANAGER pueden modificar la asignación del encargado.",
            )
        if payload.site_id != site_id:
            raise HTTPException(status_code=422, detail="site_id no coincide con la ruta.")
        saved = storage.upsert_site_assignment(payload)
        return {"site_id": site_id, "assigned": True, "assignment": saved.model_dump()}

    @app.delete("/api/v1/sites/{site_id}/assignment")
    async def delete_site_assignment(
        site_id: str,
        x_actor_role: str | None = Depends(trusted_role),
    ) -> dict[str, Any]:
        if x_actor_role not in AUTHORIZED_REVIEW_ROLES:
            raise HTTPException(
                status_code=403,
                detail="Solo QUALITY_LEAD o SITE_MANAGER pueden quitar la asignación del encargado.",
            )
        removed = storage.delete_site_assignment(site_id)
        return {"site_id": site_id, "removed": removed, "warning": "Falta asignar encargado"}

    # --- Sesiones y controles esperados (P0 Revisión 3) ---

    @app.post("/api/v1/sessions")
    async def create_session(req: CreateSessionRequest, request: Request) -> JSONResponse:
        if not cfg.development:
            if "site_id" not in req.model_fields_set:
                req.site_id = cfg.site_id
            if req.site_id != cfg.site_id:
                raise HTTPException(403, "Obra no autorizada.")
            req.inspector_id = request.state.account["actor_id"]
        proto = _require_protocols()
        selected_rooms = req.room_codes or ([req.room_code] if req.room_code else list(proto.rooms.keys()))
        if req.plan:
            if req.room_codes is not None or req.room_code is not None or not req.unit_id.strip():
                raise HTTPException(422, "Indica una unidad y usa solo el alcance confirmado del plano.")
            selected_rooms = [room.room_code for room in req.plan.rooms]
            if len({r.label.casefold() for r in req.plan.rooms}) != len(selected_rooms):
                raise HTTPException(422, "Distingue los recintos repetidos con nombres únicos.")
        invalid = [r for r in selected_rooms if r not in proto.rooms]
        if invalid:
            raise HTTPException(status_code=422, detail=f"Recintos inválidos: {invalid}")

        now_iso = datetime.now(timezone.utc).isoformat()
        unit_upper = req.unit_id.strip().upper()
        session_id = req.session_id or f"ses_{unit_upper.lower().replace(' ', '_')}_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"
        if not SAFE_ID_RE.match(session_id):
            raise HTTPException(status_code=422, detail="session_id inválido.")

        existing = storage.get_session(session_id)
        if existing is not None:
            if (existing.plan != req.plan or existing.site_id != req.site_id
                    or existing.unit_id != unit_upper or existing.inspector_id != req.inspector_id
                    or existing.room_codes != selected_rooms):
                raise HTTPException(409, "La visita ya tiene otro alcance confirmado.")
            return JSONResponse(status_code=200, content=_build_session_snapshot(session_id, request))
        if req.plan and req.plan.protocol_version != proto.protocol_version:
            raise HTTPException(409, "El protocolo cambió. Revisa el alcance antes de iniciar.")

        controls: list[ControlInstance] = []
        for index, rcode in enumerate(selected_rooms):
            label = req.plan.rooms[index].label if req.plan else None
            room_key = f"r{index}" if req.plan else rcode
            room = proto.rooms[rcode]
            for step in sorted(room.steps, key=lambda s: (s.order, s.step_code)):
                inst_id = f"{session_id}__{room_key}__{step.step_code}"
                controls.append(
                    ControlInstance(
                        instance_id=inst_id,
                        session_id=session_id,
                        room_code=rcode,
                        room_label=label,
                        room_index=index if req.plan else 0,
                        step_code=step.step_code,
                        step_order=step.order,
                        title=step.title,
                        capture_mode=step.capture_mode,
                        required_evidence=list(step.required_evidence),
                        specialty=step.specialty,
                        severity=step.severity,
                        voice_prompt=f"{label}. {step.voice_prompt}" if label else step.voice_prompt,
                        tolerance_ref=step.tolerance_ref,
                        remediation_template=step.remediation_template,
                        is_applicable=True,
                        control_state="PENDING",
                        updated_at=now_iso,
                    )
                )

        session = InspectionSession(
            session_id=session_id,
            site_id=req.site_id,
            unit_id=unit_upper,
            room_codes=selected_rooms,
            plan=req.plan,
            protocol_version=proto.protocol_version,
            inspector_id=req.inspector_id,
            status="IN_PROGRESS",
            created_at=now_iso,
            updated_at=now_iso,
        )
        storage.create_session_with_controls(session, controls)
        return JSONResponse(status_code=201, content=_build_session_snapshot(session_id, request))

    @app.get("/api/v1/sessions")
    async def list_sessions() -> dict[str, Any]:
        sessions = storage.list_sessions()
        items = []
        for s in sessions:
            ctrls = storage.list_control_instances(s.session_id)
            metrics = compute_session_metrics(ctrls)
            items.append({"session": s.model_dump(), "metrics": metrics.model_dump()})
        return {"count": len(items), "sessions": items}

    @app.get("/api/v1/sessions/{session_id}")
    async def get_session_detail(session_id: str, request: Request) -> dict[str, Any]:
        return _build_session_snapshot(session_id, request)

    @app.post("/api/v1/sessions/{session_id}/pause")
    async def pause_session(session_id: str, request: Request) -> dict[str, Any]:
        updated = storage.update_session_status(session_id, "PAUSED")
        if updated is None:
            raise HTTPException(status_code=404, detail="Sesión no encontrada.")
        return _build_session_snapshot(session_id, request)

    @app.post("/api/v1/sessions/{session_id}/resume")
    async def resume_session(session_id: str, request: Request) -> dict[str, Any]:
        updated = storage.update_session_status(session_id, "IN_PROGRESS")
        if updated is None:
            raise HTTPException(status_code=404, detail="Sesión no encontrada.")
        return _build_session_snapshot(session_id, request)

    async def check_relevance_for_step(raw: bytes, step: Any, room_code: str, scope: tuple[str, str, str], proto: Any) -> dict[str, Any]:
        if not visual_service.enabled:
            return build_alignment_payload(step=step, verdict="OFF")
        if len(raw) > max_snapshot:
            return build_alignment_payload(
                step=step, verdict="QUALITY", quality_issues=["archivo excede el tamaño máximo permitido"]
            )
        try:
            pq = evaluate_photo_quality(
                raw,
                min_sharpness=proto.globals.min_sharpness_laplacian,
                min_brightness=proto.globals.min_brightness,
                max_brightness=proto.globals.max_brightness,
            )
        except Exception:  # noqa: BLE001 — imagen corrupta o no JPEG
            return build_alignment_payload(
                step=step, verdict="QUALITY", quality_issues=["formato JPEG inválido o ilegible"]
            )
        if not pq.is_acceptable:
            return build_alignment_payload(
                step=step, verdict="QUALITY", quality_issues=pq.issues or ["foto borrosa, oscura o sobreexpuesta"]
            )
        review = await visual_service.audit_photo(raw, step, room_code, scope)
        if (
            review.get("verdict") == "UNCERTAIN"
            and review.get("initial_verdict") == "MATCH"
            and not review.get("second_read")
        ):
            review["message"] = (
                "El elemento se identificó, pero la segunda lectura no se completó. "
                "La foto se conserva para revisión."
            )
        return review

    async def check_relevance(raw, inst, step, proto):
        return await check_relevance_for_step(
            raw, step, inst.room_code, (cfg.site_id, inst.session_id, inst.instance_id), proto
        )

    @app.post("/api/v1/sessions/{session_id}/controls/{instance_id}/photo-review")
    async def review_capture(session_id: str, instance_id: str, photo: UploadFile = File(...)):
        session = storage.get_session(session_id)
        if session is None:
            raise HTTPException(404, "Sesión no encontrada.")
        if not cfg.development and session.site_id != cfg.site_id:
            raise HTTPException(403, "Obra no autorizada.")
        inst = storage.get_control_instance(instance_id)
        if inst is None or inst.session_id != session_id:
            raise HTTPException(404, "Control no encontrado en la sesión.")
        proto = _require_protocols()
        step = find_step(proto, inst.room_code, inst.step_code)
        if step is None:
            raise HTTPException(500, "Paso de protocolo inconsistente.")
        review = await check_relevance(await read_photo(photo, max_snapshot), inst, step, proto)
        if review.get("verdict") in ("QUALITY", "WRONG_OBJECT"):
            return JSONResponse(status_code=422, content=review)
        return review

    @app.post("/api/v1/sessions/{session_id}/controls/{instance_id}/evaluate")
    async def evaluate_control(
        request: Request,
        session_id: str,
        instance_id: str,
        op_id: str = Form(...),
        outcome: ControlState = Form(...),
        inspector_text: str = Form(default=""),
        reason: str = Form(default=""),
        actor_id: str = Form(default="inspector_terreno"),
        captured_at_local: str = Form(default=""),
        physical_confirmed: bool = Form(default=False),
        acoustic_classification: AcousticClassification | None = Form(default=None),
        local_comparison: LocalComparison | None = Form(default=None),
        reference_id: str = Form(default="", max_length=100),
        tap_decision: TapDecision | None = Form(default=None),
        exception_authorized_by: str = Form(default=""),
        observation_id: str = Form(default=""),
        normative_inputs: str = Form(default="", max_length=8000),
        offline_sync: bool = Form(default=False),
        photo_sha256: str = Form(default="", max_length=64),
        audio: UploadFile | None = File(default=None),
        photo: UploadFile | None = File(default=None),
        extra_photos: list[UploadFile] | None = File(default=None),
    ) -> JSONResponse:
        """Evalúa un control esperado con idempotencia estricta y validación de evidencia."""
        if not cfg.development:
            actor_id = request.state.account["actor_id"]
            if exception_authorized_by:
                raise HTTPException(403, "La excepción requiere autorización independiente.")
        proto = _require_protocols()
        session = storage.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Sesión no encontrada.")
        inst = storage.get_control_instance(instance_id)
        if inst is None or inst.session_id != session_id:
            raise HTTPException(status_code=404, detail="Control no encontrado en la sesión.")

        step = find_step(proto, inst.room_code, inst.step_code)
        if step is None:
            raise HTTPException(status_code=500, detail="Paso de protocolo inconsistente.")
        try:
            rule_inputs = parse_rule_inputs(normative_inputs)
            # Se valida antes de tocar evidencia; el resultado final se calcula más abajo.
            evaluate_normative_step(normative_checks_cfg, normative_catalog, inst.step_code, rule_inputs)
        except ValueError as exc:
            raise HTTPException(422, "Entrecruce normativo inválido.") from exc

        audio_bytes = await read_upload(audio, MAX_AUDIO_BYTES) if audio is not None else b""
        photo_bytes = await read_photo(photo, max_snapshot) if photo is not None else b""
        if photo_sha256.strip():
            expected_sha = photo_sha256.strip().lower()
            actual_sha = hashlib.sha256(photo_bytes).hexdigest().lower() if photo_bytes else ""
            if not photo_bytes or actual_sha != expected_sha:
                raise HTTPException(
                    status_code=422,
                    detail="El hash SHA-256 de la fotografía no coincide con la captura original.",
                )
        extra_photo_files = list(extra_photos or [])
        total_uploaded_photos = (1 if photo_bytes else 0) + len(extra_photo_files)
        if total_uploaded_photos > MAX_PHOTOS_PER_TURN:
            raise HTTPException(status_code=422, detail=f"Máximo {MAX_PHOTOS_PER_TURN} fotos por control.")
        extra_photo_bytes: list[bytes] = []
        for ef in extra_photo_files:
            eb = await read_photo(ef, max_snapshot)
            if eb:
                extra_photo_bytes.append(eb)

        if local_comparison:
            needs_reference = local_comparison != "NO_REFERENCE"
            if not audio_bytes or needs_reference != bool(reference_id) or "AUDIO_TAP" not in inst.required_evidence:
                raise HTTPException(422, "Comparación sin evidencia o referencia incompatible.")
        elif reference_id:
            raise HTTPException(422, "Referencia sin comparación.")
        if tap_decision and local_comparison not in ("SIMILAR", "DIFFERENT"):
            raise HTTPException(422, "Solo se acepta o rechaza un golpe comparado con su referencia.")

        hasher = hashlib.sha256()
        meta_canon = json.dumps(
            {
                "session_id": session_id,
                "instance_id": instance_id,
                "outcome": outcome,
                "inspector_text": inspector_text,
                "reason": reason,
                "actor_id": actor_id,
                "physical_confirmed": physical_confirmed,
                "acoustic_classification": acoustic_classification,
                "exception_authorized_by": exception_authorized_by,
                "observation_id": observation_id,
            },
            sort_keys=True,
            ensure_ascii=False,
        )
        hasher.update(meta_canon.encode("utf-8"))
        if rule_inputs:
            hasher.update(
                json.dumps(
                    {k: v.model_dump() for k, v in rule_inputs.items()}, sort_keys=True
                ).encode("utf-8")
            )
        if local_comparison:
            hasher.update(json.dumps([local_comparison, reference_id]).encode())
        if tap_decision:
            hasher.update(json.dumps(["tap_decision", tap_decision]).encode())
        hasher.update(audio_bytes)
        hasher.update(photo_bytes)
        for eb in extra_photo_bytes:
            hasher.update(eb)
        content_sha256 = hasher.hexdigest()

        prev = storage.lookup_idempotency(op_id)
        if prev is not None:
            prev_hash, prev_resp = prev
            if prev_hash == content_sha256:
                return JSONResponse(status_code=200, content={**prev_resp, "idempotent_replay": True,
                    "observation": public_observation(prev_resp.get("observation"), request)})
            raise HTTPException(
                status_code=409,
                detail="Conflicto de idempotencia: mismo op_id con contenido diferente.",
            )

        # Revisar cada captura antes de guardarla, incluso al sincronizar sin previsualización.
        has_defect_note = bool(inspector_text.strip()) and outcome in ("OBSERVED", "INCOMPLETE")
        pending_photos = []
        photo_reviews = []
        rejected = []
        primary_rejection: dict[str, Any] | None = None
        if visual_service.enabled and (photo_bytes or extra_photo_bytes):
            retained = []
            captures = ([photo_bytes] if photo_bytes else []) + extra_photo_bytes
            if foundry is not None:
                # Independent reads preserve input order and bound the control's wall-clock budget.
                reviews = await asyncio.gather(*(check_relevance(raw, inst, step, proto) for raw in captures))
            else:
                reviews = [await check_relevance(raw, inst, step, proto) for raw in captures]
            for index, (raw, review) in enumerate(zip(captures, reviews), 1):
                photo_reviews.append({"index": index, **review})
                if (
                    review["verdict"] == "UNAVAILABLE"
                    and visual_service.remote_configured
                    and not offline_sync
                    and not has_defect_note
                    and outcome != "OBSERVED"
                ):
                    # No confirmar la operación local ni perder el lote cuando el nodo falla.
                    raise HTTPException(503, review["message"])
                if review["verdict"] == "UNAVAILABLE":
                    review["message"] = "Foto conservada para revisión. Verificación visual no disponible."
                if review["verdict"] == "MATCH":
                    retained.append(raw)
                else:
                    if primary_rejection is None:
                        primary_rejection = dict(review)
                    if review["verdict"] in ("UNCERTAIN", "UNAVAILABLE"):
                        pending_photos.append((index, raw))
                    rejected.append(f"Foto {index}: {review['message']}")
            photo_bytes = retained[0] if retained else b""
            extra_photo_bytes = retained[1:]

        now_iso = datetime.now(timezone.utc).isoformat()
        captured_ts = captured_at_local or now_iso
        attempt_no = storage.next_attempt_number(instance_id)
        attempt_id = f"att_{instance_id}_{attempt_no:03d}"

        provided_kinds: set[EvidenceKind] = set(inst.provided_evidence)
        evidence_urls: dict[str, str] = dict(inst.evidence_urls)
        evidence_ids: list[str] = []
        ai_indication: dict[str, object] = {}
        photo_quality_dict: dict[str, object] | None = None
        photo_rejected = False
        new_primary_photo = False
        acoustic_result_dict: dict[str, object] | None = None
        acoustic_check: dict[str, object] | None = inst.acoustic_check
        detected_acoustic = acoustic_classification

        if photo_reviews:
            ai_indication["photo_reviews"] = photo_reviews
        if pending_photos or photo_bytes:
            # Los intentos históricos conservan los archivos del lote anterior.
            evidence_urls = {k: v for k, v in evidence_urls.items() if not k.startswith("PENDING_PHOTO_")}
        for index, raw in pending_photos:
            key = hashlib.sha256(instance_id.encode()).hexdigest()[:20]
            saved = vault.save_jpeg(f"pending_{key}_{attempt_no}_{index}", raw)
            storage.record_evidence_blob(
                evidence_id=saved.file_id, kind="PHOTO", file_path=str(saved.path),
                sha256=saved.sha256, size_bytes=saved.size_bytes,
                quality_dict={"review": "PENDING"}, captured_by=actor_id,
                captured_at_local=captured_ts, instance_id=instance_id,
            )
            evidence_ids.append(saved.file_id)
            evidence_urls[f"PENDING_PHOTO_{index}"] = saved.relative_url
        if not pending_photos and any(k.startswith("PENDING_PHOTO_") for k in evidence_urls):
            rejected.append("Hay fotos pendientes de revisión. Adjunta una toma clara.")
        if audio_bytes:
            try:
                tap_res = analyze_ceramic_tap_wav(audio_bytes)
                acoustic_result_dict = tap_res.model_dump()
                if local_comparison:
                    # El perfil local y la regla histórica miden cosas distintas.
                    detected_acoustic = None
                    ai_indication["local_comparison"] = local_comparison
                    ai_indication["reference_id"] = reference_id or None
                else:
                    detected_acoustic = detected_acoustic or tap_res.classification
                ai_indication["acoustic"] = acoustic_result_dict
                inst_hash = hashlib.sha256(instance_id.encode("utf-8")).hexdigest()[:10]
                inst_slug = f"{re.sub(r'[^A-Za-z0-9_-]', '_', instance_id)[:40]}_{inst_hash}"
                audio_file_id = f"{inst_slug}_a{attempt_no:02d}"
                saved_wav = vault.save_wav(audio_file_id, audio_bytes)
                storage.record_evidence_blob(
                    evidence_id=saved_wav.file_id,
                    kind="AUDIO_WAV",
                    file_path=str(saved_wav.path),
                    sha256=saved_wav.sha256,
                    size_bytes=saved_wav.size_bytes,
                    quality_dict=acoustic_result_dict,
                    captured_by=actor_id,
                    captured_at_local=captured_ts,
                    instance_id=instance_id,
                )
                provided_kinds.add("AUDIO_TAP")
                evidence_urls["AUDIO_TAP"] = saved_wav.relative_url
                evidence_ids.append(saved_wav.file_id)
                if local_comparison:
                    acoustic_check = build_tap_check(
                        local_comparison, tap_decision, reference_id,
                        saved_wav.relative_url, captured_ts,
                    )
                    ai_indication["tap_decision"] = tap_decision
            except Exception as exc:  # noqa: BLE001 — validación explícita WAV
                raise HTTPException(status_code=422, detail="Audio inválido.") from exc

        if photo_bytes:
            try:
                pq = evaluate_photo_quality(
                    photo_bytes,
                    min_sharpness=proto.globals.min_sharpness_laplacian,
                    min_brightness=proto.globals.min_brightness,
                    max_brightness=proto.globals.max_brightness,
                )
                photo_quality_dict = pq.model_dump()
                ai_indication["photo_quality"] = photo_quality_dict
                photo_rejected = not pq.is_acceptable
                if photo_rejected and primary_rejection is None:
                    primary_rejection = build_alignment_payload(
                        step=step, verdict="QUALITY", quality_issues=pq.issues
                    )
                if photo_rejected and not offline_sync and not has_defect_note:
                    q_payload = primary_rejection or build_alignment_payload(
                        step=step, verdict="QUALITY", quality_issues=pq.issues
                    )
                    partial_inst = inst.model_copy(
                        update={
                            "provided_evidence": sorted(provided_kinds) if audio_bytes else inst.provided_evidence,
                            "evidence_urls": evidence_urls if audio_bytes else inst.evidence_urls,
                            "acoustic_check": acoustic_check if audio_bytes else inst.acoustic_check,
                            "control_state": "INCOMPLETE",
                            "visual_validation_status": "rejected_evidence",
                            "requires_recapture": True,
                            "visual_rejection": q_payload,
                            "updated_at": now_iso,
                        }
                    )
                    att = ControlAttempt(
                        attempt_id=attempt_id,
                        instance_id=instance_id,
                        attempt_no=attempt_no,
                        actor_id=actor_id,
                        captured_at_local=captured_ts,
                        evaluation_outcome="INCOMPLETE",
                        evidence_ids=evidence_ids,
                        ai_indication=ai_indication,
                        human_confirmation_text=inspector_text,
                        reason="Foto insuficiente",
                        content_sha256=content_sha256,
                    )
                    storage.record_control_attempt_and_update(att, partial_inst)
                    snapshot_bad = _build_session_snapshot(session_id, request)
                    resp_bad = {
                        **q_payload,
                        "detail": q_payload["rejection_reason"],
                        "saved_evidence_ids": evidence_ids,
                        "photo_quality": photo_quality_dict,
                        "acoustic_result": acoustic_result_dict,
                        "agent_message": (
                            f"Foto insuficiente ({'; '.join(pq.issues)}). "
                            "No se perdió el audio previo; repite la foto o deja este punto pendiente."
                        ),
                        "control": partial_inst.model_dump(),
                        "control_state": "INCOMPLETE",
                        "metrics": snapshot_bad["metrics"],
                        "next_control": snapshot_bad["next_control"],
                        "omitted_controls": snapshot_bad["omitted_controls"],
                        "missing_evidence": [
                            e for e in step.required_evidence if e not in provided_kinds
                        ],
                    }
                    return JSONResponse(status_code=422, content=resp_bad)

                if not photo_rejected:
                    inst_hash = hashlib.sha256(instance_id.encode("utf-8")).hexdigest()[:10]
                    inst_slug = f"{re.sub(r'[^A-Za-z0-9_-]', '_', instance_id)[:40]}_{inst_hash}"
                    photo_file_id = f"{inst_slug}_p{attempt_no:02d}"
                    saved_jpg = vault.save_jpeg(photo_file_id, photo_bytes)
                    storage.record_evidence_blob(
                        evidence_id=saved_jpg.file_id,
                        kind="PHOTO",
                        file_path=str(saved_jpg.path),
                        sha256=saved_jpg.sha256,
                        size_bytes=saved_jpg.size_bytes,
                        quality_dict=photo_quality_dict,
                        captured_by=actor_id,
                        captured_at_local=captured_ts,
                        instance_id=instance_id,
                    )
                    provided_kinds.add("PHOTO")
                    evidence_urls = {k: v for k, v in evidence_urls.items() if not k.startswith("PHOTO_")}
                    evidence_urls["PHOTO"] = saved_jpg.relative_url
                    evidence_ids.append(saved_jpg.file_id)
                    new_primary_photo = True
            except HTTPException:
                raise
            except Exception as exc:  # noqa: BLE001 — validación explícita foto
                raise HTTPException(status_code=422, detail="Foto inválida. Usa una captura JPEG válida.") from exc

        extra_valid_bytes: list[bytes] = []
        if extra_photo_bytes:
            inst_hash = hashlib.sha256(instance_id.encode("utf-8")).hexdigest()[:10]
            inst_slug = f"{re.sub(r'[^A-Za-z0-9_-]', '_', instance_id)[:40]}_{inst_hash}"
            for idx, eb in enumerate(extra_photo_bytes, start=2):
                try:
                    epq = evaluate_photo_quality(
                        eb,
                        min_sharpness=proto.globals.min_sharpness_laplacian,
                        min_brightness=proto.globals.min_brightness,
                        max_brightness=proto.globals.max_brightness,
                    )
                except Exception:  # noqa: BLE001 — omitir extra corrupta sin perder principal
                    continue
                if not epq.is_acceptable:
                    continue
                extra_file_id = f"{inst_slug}_p{attempt_no:02d}_x{idx}"
                saved_extra = vault.save_jpeg(extra_file_id, eb)
                storage.record_evidence_blob(
                    evidence_id=saved_extra.file_id,
                    kind="PHOTO",
                    file_path=str(saved_extra.path),
                    sha256=saved_extra.sha256,
                    size_bytes=saved_extra.size_bytes,
                    quality_dict=epq.model_dump(),
                    captured_by=actor_id,
                    captured_at_local=captured_ts,
                    instance_id=instance_id,
                )
                provided_kinds.add("PHOTO")
                evidence_urls[f"PHOTO_{idx}"] = saved_extra.relative_url
                evidence_ids.append(saved_extra.file_id)
                extra_valid_bytes.append(eb)

        if physical_confirmed:
            provided_kinds.add("PHYSICAL_CONFIRM")

        # Examen normativo de referencia: solo cuando el control se evalúa de verdad.
        normative_results = [] if outcome == "NOT_APPLICABLE" else list(inst.normative_checks)
        if outcome not in ("NOT_APPLICABLE", "DEFERRED"):
            normative_results = evaluate_normative_step(
                normative_checks_cfg, normative_catalog, inst.step_code, rule_inputs
            )
            if normative_results:
                ai_indication["normative_checks"] = normative_results

        # La calidad técnica no es validez semántica ni cumplimiento.
        visual_assessment = None
        visual_blockers: list[str] = list(rejected)
        if rejected and not photo_bytes:
            visual_assessment = unavailable(" ".join(rejected))
            ai_indication["visual_assessment"] = visual_assessment
        if outcome == "OBSERVED" and photo_bytes and not photo_rejected and visual_service.enabled:
            # Advisory only. An unavailable model must never suppress the inspector's finding.
            applicable = {r["rule_id"] for r in normative_results if r["outcome"] != "NO_APLICA"}
            refs = [r for r in step_check_catalog(normative_checks_cfg, normative_catalog).get(inst.step_code, [])
                    if r["rule_id"] in applicable]
            visual_assessment = await visual_service.evaluate(
                photo_bytes, step, refs, extra_photos=extra_valid_bytes or None
            )
            ai_indication["visual_assessment"] = visual_assessment
        if outcome == "CONFORMANT":
            visual_blockers.extend(normative_blockers(normative_results))
            if "PHOTO" in step.required_evidence:
                if not physical_confirmed:
                    visual_blockers.append("Confirma personalmente el elemento, las pruebas y los criterios aplicables.")
                if not normative_results or normative_checks_cfg is None or len(normative_results) != len(normative_checks_cfg.steps.get(inst.step_code, [])):
                    visual_blockers.append("Catálogo normativo incompleto o no disponible; requiere revisión.")
                elif all(r["outcome"] == "NO_APLICA" for r in normative_results):
                    visual_blockers.append("Ninguna regla declarada aplicable; revisa la aplicabilidad del control.")
                semantic_photo = photo_bytes if not photo_rejected else b""
                semantic_extras = list(extra_valid_bytes)
                if not semantic_photo and not rejected and not photo_rejected and evidence_urls.get("PHOTO"):
                    # Revalidar evidencia previa; solo rutas locales generadas por la bóveda.
                    try:
                        photo_id = evidence_urls["PHOTO"].rsplit("/", 1)[-1].removesuffix(".jpg")
                        semantic_photo = vault.resolve_safe_path(photo_id).read_bytes()
                        prior_quality = evaluate_photo_quality(semantic_photo, min_sharpness=proto.globals.min_sharpness_laplacian,
                            min_brightness=proto.globals.min_brightness, max_brightness=proto.globals.max_brightness)
                        if not prior_quality.is_acceptable:
                            semantic_photo = b""
                        for name, url in sorted(evidence_urls.items()):
                            if name.startswith("PHOTO_"):
                                file_id = url.rsplit("/", 1)[-1].removesuffix(".jpg")
                                semantic_extras.append(vault.resolve_safe_path(file_id).read_bytes())
                    except (ValueError, OSError):
                        semantic_photo = b""
                if not semantic_photo:
                    if not rejected:
                        visual_blockers.append("Foto insuficiente; repite la captura. " + (
                            "; ".join(str(issue) for issue in (photo_quality_dict or {}).get("issues", []))
                        ))
                elif visual_service.enabled:
                    # Incluir solamente las reglas asociadas al control y declaradas aplicables.
                    applicable = {r["rule_id"] for r in normative_results if r["outcome"] != "NO_APLICA"}
                    refs = [r for r in step_check_catalog(normative_checks_cfg, normative_catalog).get(inst.step_code, [])
                            if r["rule_id"] in applicable]
                    visual_assessment = await visual_service.evaluate(semantic_photo, step, refs, extra_photos=semantic_extras)
                    if visual_assessment["status"] != "VISIBLE_NO_FINDING":
                        visual_blockers.append(visual_assessment["summary"])
                else:
                    visual_assessment = unavailable("Modo manual: conformidad registrada por el inspector, no por visión IA.")
                if visual_assessment is not None:
                    ai_indication["visual_assessment"] = visual_assessment
            if visual_blockers:
                ai_indication["conformity_blockers"] = visual_blockers

        # No silenciar un hallazgo informado aunque la fotografía sea rechazada.
        # Al contar evidencia, una captura nueva rechazada no puede reemplazar la evidencia anterior.
        missing, missing_msg = missing_evidence_prompt(step, provided_kinds)
        # La instancia conserva el alcance original aunque cambie el protocolo en disco.
        all_required_evidence = not missing and set(inst.required_evidence).issubset(provided_kinds)
        if photo_rejected:
            missing_msg = "Foto insuficiente; repite la captura. " + "; ".join(
                str(issue) for issue in (photo_quality_dict or {}).get("issues", [])
            )
        effective_state: ControlState = outcome
        is_applicable = inst.is_applicable
        na_reason = inst.na_reason
        deferred_reason = ""
        agent_message = ""
        created_obs: ObservationRecord | None = None
        recipient_warning: str | None = None

        # Determinar estado de validación visual y bloqueo de cierre HITL
        unretained_rejection = photo_rejected or (bool(rejected) and not photo_bytes)
        if unretained_rejection:
            has_hard_reject = photo_rejected or any(
                r.get("verdict") in ("QUALITY", "WRONG_OBJECT") for r in photo_reviews
            ) or not photo_reviews
            next_visual_status = "rejected_evidence" if has_hard_reject else "pending_visual_verification"
            next_requires_recapture = True
            next_visual_rejection = primary_rejection or build_alignment_payload(
                step=step, verdict="UNCERTAIN" if next_visual_status == "pending_visual_verification" else "QUALITY"
            )
        elif new_primary_photo and not rejected and all_required_evidence:
            next_visual_status = "aligned"
            next_requires_recapture = False
            next_visual_rejection = None
        else:
            next_visual_status = inst.visual_validation_status
            next_requires_recapture = inst.requires_recapture
            next_visual_rejection = inst.visual_rejection

        should_create_obs = False
        online_visual_rejected = (not offline_sync) and (not has_defect_note) and unretained_rejection

        if outcome == "NOT_APPLICABLE":
            if not reason.strip():
                raise HTTPException(
                    status_code=422,
                    detail="Debes indicar motivo para marcar un control como no aplicable.",
                )
            is_applicable = False
            na_reason = reason.strip()
            effective_state = "NOT_APPLICABLE"
            agent_message = f"Control marcado como no aplicable: {na_reason}."
        elif outcome == "DEFERRED":
            deferred_reason = reason.strip() or "Postergado por el inspector."
            effective_state = "DEFERRED"
            agent_message = missing_msg or f"Control postergado: {deferred_reason}."
        else:
            # Si el inspector informó una anomalía, registrar hallazgo SIEMPRE (aunque falte evidencia).
            should_create_obs = outcome == "OBSERVED" or bool(
                outcome == "INCOMPLETE" and inspector_text.strip()
            )
            if rejected:
                effective_state = "INCOMPLETE"
                agent_message = ("Hallazgo registrado. " if should_create_obs else "") + " ".join(rejected)
            elif missing and not exception_authorized_by.strip():
                if inst.control_state == "OBSERVED" and outcome == "OBSERVED":
                    effective_state = "OBSERVED"
                else:
                    effective_state = "INCOMPLETE"
                agent_message = missing_msg or "Falta evidencia obligatoria."
            elif outcome == "OBSERVED" and photo_rejected:
                effective_state = "INCOMPLETE"
                agent_message = missing_msg or "Hallazgo registrado; falta evidencia suficiente."
            elif outcome == "CONFORMANT" and visual_blockers:
                effective_state = "INCOMPLETE"
                agent_message = "Control pendiente: " + " ".join(visual_blockers)
            else:
                effective_state = outcome if outcome in ("CONFORMANT", "OBSERVED") else "INCOMPLETE"
                agent_message = (
                    "Conformidad registrada por el inspector; no constituye certificación normativa."
                    if effective_state == "CONFORMANT"
                    else "Control registrado como observado." if effective_state == "OBSERVED"
                    else "Control pendiente de evidencia o revisión."
                )

            if should_create_obs and not online_visual_rejected:
                obs_id = observation_id or f"obs_{session.unit_id.lower()}_{step.step_code.lower()}_{attempt_no:02d}_{op_id[-6:]}"
                obs_id = re.sub(r"[^A-Za-z0-9_-]", "_", obs_id)[:80]
                matched_contract = (
                    match_contract_for_specialty(contracts, step.specialty)
                    if contracts is not None
                    else None
                )
                assignment = storage.get_site_assignment(session.site_id)
                outbox_status = "PENDING" if assignment else "PENDING_RECIPIENT"
                delivery_status: DeliveryStatus = (
                    "PENDING_DISPATCH" if assignment else "PENDING_RECIPIENT"
                )
                outbox_err = None if assignment else "Falta asignar encargado"
                if assignment is None:
                    recipient_warning = "Falta asignar encargado"

                obs_record = ObservationRecord(
                    observation_id=obs_id,
                    site_id=session.site_id,
                    unit_id=session.unit_id,
                    room_code=inst.room_code,
                    room_label=inst.room_label,
                    step_code=inst.step_code,
                    specialty=step.specialty,
                    subcontractor_id=matched_contract.subcontractor_id if matched_contract else "",
                    contract_code=matched_contract.contract_code if matched_contract else "",
                    clause_ref=matched_contract.clause_ref if matched_contract else "",
                    sla_hours=matched_contract.sla_hours if matched_contract else 0,
                    severity=step.severity,
                    status="OPEN",
                    summary=inspector_text.strip() or step.title,
                    recommended_action=step.remediation_template,
                    evidence_before_url=(evidence_urls.get("PHOTO")
                                         or next((v for k, v in evidence_urls.items() if k.startswith("PENDING_PHOTO_")), "")
                                         or evidence_urls.get("AUDIO_TAP", "")),
                    acoustic_classification=detected_acoustic,
                    local_comparison=local_comparison,
                    reference_id=reference_id or None,
                    tap_decision=tap_decision,
                    inspector_note=inspector_text.strip(),
                    created_at=captured_ts,
                    delivery_status=delivery_status,
                    origin="FIELD_INSPECTION",
                    session_id=session_id,
                    instance_id=instance_id,
                    review_status="PENDING_REVIEW",
                    evidence_pending=not all_required_evidence or bool(rejected) or photo_rejected or next_requires_recapture,
                    visual_validation_status=next_visual_status,
                    requires_recapture=next_requires_recapture,
                    contract_match_verified=matched_contract is not None,
                    normative_checks=normative_results,
                )
                created_obs, obs_created = storage.insert_observation_atomic(
                    record=obs_record,
                    retry_pending=not observation_id,
                    outbox_ttl_s=proto.globals.outbox_ttl_s,
                    enqueue_outbox=True,
                    outbox_initial_status=outbox_status,
                    outbox_last_error=outbox_err,
                )
                if obs_created and assignment is not None:
                    pending = [
                        i for i in storage.list_pending_outbox() if i.observation_id == obs_id
                    ]
                    if pending:
                        target_dispatcher = demo_dispatcher if _is_demo_request(request) or session.site_id == DEMO_SITE_ID else dispatcher
                        target_dispatcher.dispatch_item(pending[0])
                    created_obs = storage.get_observation(obs_id) or created_obs

        updated_inst = inst.model_copy(
            update={
                "is_applicable": is_applicable,
                "na_reason": na_reason,
                "control_state": effective_state,
                "provided_evidence": sorted(provided_kinds),
                "evidence_urls": evidence_urls,
                "latest_attempt_id": attempt_id,
                "deferred_reason": deferred_reason,
                "exception_authorized_by": exception_authorized_by.strip() or inst.exception_authorized_by,
                "normative_checks": normative_results,
                "acoustic_check": acoustic_check,
                "visual_validation_status": next_visual_status,
                "requires_recapture": next_requires_recapture,
                "visual_rejection": next_visual_rejection,
                "updated_at": now_iso,
            }
        )
        attempt = ControlAttempt(
            attempt_id=attempt_id,
            instance_id=instance_id,
            attempt_no=attempt_no,
            actor_id=actor_id,
            captured_at_local=captured_ts,
            evaluation_outcome=effective_state,
            evidence_ids=evidence_ids,
            ai_indication=ai_indication,
            human_confirmation_text=inspector_text,
            reason=reason,
            content_sha256=content_sha256,
        )
        storage.record_control_attempt_and_update(attempt, updated_inst)
        if new_primary_photo and all_required_evidence and not rejected and not next_requires_recapture:
            storage.resolve_observation_recapture(session_id, instance_id, evidence_urls["PHOTO"],
                                                attempt_id=attempt_id)
            if created_obs is not None:
                created_obs = storage.get_observation(created_obs.observation_id) or created_obs

        snapshot = _build_session_snapshot(session_id, request)
        response_payload = {
            "idempotent_replay": False,
            "agent_message": agent_message,
            "missing_evidence": missing,
            "recipient_warning": recipient_warning or snapshot["recipient_warning"],
            "acoustic_result": acoustic_result_dict,
            "photo_quality": photo_quality_dict,
            "photo_reviews": photo_reviews,
            "control": updated_inst.model_dump(),
            "observation": public_observation(created_obs.model_dump(), request) if created_obs else None,
            "normative_checks": normative_results,
            "normative_exam": exam_envelope(checks_version) if normative_results else None,
            "visual_assessment": visual_assessment,
            "conformity_blockers": visual_blockers,
            "metrics": snapshot["metrics"],
            "next_control": snapshot["next_control"],
            "omitted_controls": snapshot["omitted_controls"],
        }
        await hub.broadcast(
            {"type": "session.updated", "session_id": session_id, "metrics": snapshot["metrics"]}
        )
        if online_visual_rejected:
            gate_payload = next_visual_rejection or build_alignment_payload(step=step, verdict="WRONG_OBJECT")
            return JSONResponse(
                status_code=422,
                content={
                    **gate_payload,
                    "detail": gate_payload.get("rejection_reason") or agent_message,
                    "control_state": updated_inst.control_state,
                    **response_payload,
                },
            )
        storage.save_idempotency(op_id, content_sha256, response_payload)
        return JSONResponse(status_code=201, content=response_payload)

    @app.post("/api/v1/sessions/{session_id}/reports")
    async def create_session_report(
        request: Request,
        background_tasks: BackgroundTasks,
        session_id: str,
        req: CreateReportRequest | None = None,
    ) -> JSONResponse:
        """Emite una nueva versión inmutable del informe dirigido al encargado de obra."""
        options = req or CreateReportRequest()
        if not cfg.development:
            options.actor_id = request.state.account["actor_id"]
        session = storage.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="Sesión no encontrada.")
        controls = storage.list_control_instances(session_id)
        metrics = compute_session_metrics(controls)
        omitted = list_omitted_controls(controls)
        observations = storage.list_observations(session_id=session_id, include_seed=False)
        assignment = storage.get_site_assignment(session.site_id)

        report_state: ReportState = "COMPLETE" if metrics.pending_p == 0 else "PARTIAL"
        version_no = storage.next_report_version(session_id)
        report_id = f"rep_{session_id}_v{version_no}"
        now_iso = datetime.now(timezone.utc).isoformat()

        recipient_warning = None if assignment else "Falta asignar encargado"
        delivery_status: DeliveryStatus = (
            "PENDING_RECIPIENT"
            if assignment is None
            else "LOCAL_ONLY"
        )

        acoustic_exam = [
            {
                "instance_id": c.instance_id,
                "room_code": c.room_code,
                "room_label": c.room_label,
                "step_code": c.step_code,
                "title": c.title,
                "control_state": c.control_state,
                **c.acoustic_check,
            }
            for c in controls
            if c.acoustic_check
        ]
        tap_by_instance = {item["instance_id"]: item for item in acoustic_exam}
        findings = [
            {
                "observation_id": o.observation_id,
                "instance_id": o.instance_id,
                "room_code": o.room_code,
                "room_label": o.room_label,
                "step_code": o.step_code,
                "severity": o.severity,
                "review_status": o.review_status,
                "evidence_pending": o.evidence_pending,
                "inspector_text": o.inspector_note or o.summary,
                "ai_indication": o.acoustic_classification,
                "local_comparison": o.local_comparison,
                "reference_id": o.reference_id,
                "evidence_before_url": o.evidence_before_url,
                "evidence_after_url": o.evidence_after_url,
                "contract_verified": o.contract_match_verified,
                "contract_code": o.contract_code if o.contract_match_verified else None,
                "clause_ref": o.clause_ref if o.contract_match_verified else None,
                "normative_checks": o.normative_checks,
                "normative_review": o.normative_review,
                "tap_check": tap_by_instance.get(o.instance_id or ""),
            }
            for o in observations
        ]
        normative_exam = [
            {
                "instance_id": c.instance_id,
                "room_code": c.room_code,
                "room_label": c.room_label,
                "step_code": c.step_code,
                "title": c.title,
                "control_state": c.control_state,
                "checks": c.normative_checks,
            }
            for c in controls
            if c.normative_checks
        ]
        all_checks = [chk for item in normative_exam for chk in item["checks"]]

        report = InspectionReportVersion(
            report_id=report_id,
            session_id=session_id,
            version_no=version_no,
            report_state=report_state,
            site_id=session.site_id,
            unit_id=session.unit_id,
            room_codes=session.room_codes,
            plan=session.plan,
            inspector_id=session.inspector_id,
            protocol_version=session.protocol_version,
            recipient_name=assignment.manager_name if assignment else None,
            recipient_channel=assignment.manager_channel if assignment else None,
            recipient_warning=recipient_warning,
            metrics=metrics,
            omitted_controls=omitted,
            findings=findings,
            scope_limitation_note=(
                f"Métricas válidas exclusivamente para la unidad {session.unit_id} "
                f"({', '.join(r.label for r in session.plan.rooms) if session.plan else ', '.join(session.room_codes)}); no generalizar al avance total de obra."
            ),
            delivery_status=delivery_status,
            created_at=now_iso,
            normative_exam=normative_exam,
            normative_summary=summarize_normative(all_checks) if all_checks else {},
            normative_notice=exam_envelope(checks_version)["notice"] if all_checks else None,
            acoustic_exam=acoustic_exam,
            acoustic_notice=TAP_REPORT_NOTICE if acoustic_exam else None,
        )
        request_hash = hashlib.sha256(options.model_dump_json().encode()).hexdigest()
        # Clientes anteriores sin op_id: reutilizar la misma versión si el contenido no cambió.
        content = report.model_dump_json(
            exclude={"created_at", "report_id", "version_no", "telegram_destination", "proposal_deliveries"}
        )
        key = options.op_id or "legacy:" + hashlib.sha256(content.encode()).hexdigest()
        prior = storage.lookup_report_request(session_id, key)
        if prior:
            if prior[0] != request_hash:
                raise HTTPException(409, "La operación corresponde a otra solicitud.")
            return JSONResponse(status_code=200, content=prior[1].public_payload())
        report.render_snapshot = _report_render_snapshot(session.site_id, session.unit_id, controls, observations)
        if foundry is not None:
            report.organization = await report_agent.organize(report, controls, observations)
            findings_rank = {oid: i for i, oid in enumerate(report.organization.ordered_observation_ids)}
            pending_rank = {iid: i for i, iid in enumerate(report.organization.ordered_pending_ids)}
            report.findings.sort(key=lambda item: findings_rank.get(str(item["observation_id"]), len(findings_rank)))
            report.omitted_controls.sort(key=lambda item: pending_rank.get(str(item["instance_id"]), len(pending_rank)))
        demo_req = _is_demo_request(request)
        async_delivery = (
            not demo_req and foundry is not None and assignment is not None and not cfg.offline_mode
            and isinstance(channel, TelegramHttpChannel) and channel.is_enabled()
        )
        if async_delivery:
            report.delivery_status = "PENDING_DISPATCH"
        try:
            report, created = storage.save_report_version(report, key, request_hash)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc
        if not created:
            return JSONResponse(status_code=200, content=report.public_payload())
        if async_delivery:
            active_report_dispatches.add(report.report_id)
            background_tasks.add_task(_dispatch_created_report, report)
        elif assignment is not None:
            report, _ = await _dispatch_report_via_channel(
                report, force_send=False, demo_mode=demo_req
            )
        await hub.broadcast({"type": "report.created", "report": report.public_payload()})
        return JSONResponse(status_code=201, content=report.public_payload())

    @app.post("/api/v1/reports/{report_id}/send-telegram")
    async def send_report_telegram(request: Request, report_id: str) -> dict[str, Any]:
        """Envía o reenvía un informe versionado al bot de Telegram configurado."""
        report = storage.get_report(report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Informe no encontrado.")
        if not cfg.development and report.site_id != cfg.site_id:
            raise HTTPException(status_code=403, detail="Obra no autorizada.")
        if report_id in active_report_dispatches:
            raise HTTPException(409, "El envío del informe está en curso.")
        active_report_dispatches.add(report_id)
        try:
            updated_report, res = await _dispatch_report_via_channel(
                report, force_send=True, demo_mode=_is_demo_request(request)
            )
        finally:
            active_report_dispatches.discard(report_id)
        await hub.broadcast({"type": "report.updated", "report": updated_report.public_payload()})
        return {
            "report_id": updated_report.report_id,
            "delivery_status": updated_report.delivery_status,
            "outcome": res.outcome if res else "OFFLINE_LOCAL",
            "provider_message_id": res.provider_message_id if res else None,
            "error": res.error if res else None,
            "latency_ms": round(res.latency_ms, 1) if res else 0.0,
            "sent_parts": list(res.sent_parts) if res else [],
            "report": updated_report.public_payload(),
        }

    @app.get("/api/v1/reports/{report_id}/export")
    async def export_report_html(
        report_id: str,
        download: bool = Query(default=False),
    ) -> HTMLResponse:
        """Devuelve el informe ejecutivo autocontenido en HTML (imprimible a PDF)."""
        report = storage.get_report(report_id)
        if report is None:
            raise HTTPException(status_code=404, detail="Informe no encontrado.")
        if not cfg.development and report.site_id != cfg.site_id:
            raise HTTPException(status_code=403, detail="Obra no autorizada.")
        bundle = _build_report_bundle_for(report)
        disp = "attachment" if download else "inline"
        return HTMLResponse(
            content=bundle.html_bytes.decode("utf-8"),
            headers={"Content-Disposition": f'{disp}; filename="{bundle.html_filename}"'},
        )

    @app.get("/api/v1/manager/dashboard")
    async def manager_dashboard(
        site_id: str | None = Query(default=None),
        include_seed: bool = Query(default=False),
    ) -> dict[str, Any]:
        """Tablero ejecutivo consolidado para el Jefe de Obra / Encargado de Calidad."""
        if not cfg.development:
            if site_id is not None and site_id != cfg.site_id:
                raise HTTPException(403, "Obra no autorizada.")
            site_id = cfg.site_id
        return build_manager_dashboard(
            storage=storage,
            protocols=protocols,
            contracts=contracts,
            site_id=site_id,
            include_seed=include_seed,
            telegram_status=_telegram_status_summary(),
        )

    @app.get("/api/v1/manager/inbox")
    async def manager_inbox(site_id: str | None = Query(default=None)) -> dict[str, Any]:
        """Bandeja del encargado: informes versionados y hallazgos pendientes de revisión."""
        if not cfg.development:
            if site_id is not None and site_id != cfg.site_id:
                raise HTTPException(403, "Obra no autorizada.")
            site_id = cfg.site_id
        reports = storage.list_reports()
        if site_id is not None:
            reports = [r for r in reports if r.site_id == site_id]
        obs = storage.list_observations(include_seed=False)
        pending_review = [o for o in obs if o.review_status != "CLOSED_BY_HUMAN"]
        assignments = storage.list_site_assignments()
        if site_id is not None:
            sessions = {s.session_id for s in storage.list_sessions() if s.site_id == site_id}
            pending_review = [
                o for o in pending_review
                if (o.session_id in sessions if o.session_id else o.site_id == site_id)
            ]
            assignments = [a for a in assignments if a.site_id == site_id]
        normative_pending = [
            o for o in pending_review
            if o.normative_review is None
            and any(c.get("outcome") in ("NO_CUMPLE", "REQUIERE_REVISION") for c in o.normative_checks)
        ]
        return {
            "site_assignments": [a.model_dump() for a in assignments],
            "normative_exam": exam_envelope(checks_version),
            "normative_pending_count": len(normative_pending),
            "reports_count": len(reports),
            "pending_review_count": len(pending_review),
            "reports": [r.public_payload() for r in reports],
            "pending_observations": [o.model_dump() for o in pending_review],
        }

    # --- Rutas clásicas conservadas y alineadas a Revisión 3 ---

    @app.post("/api/v1/inspections/analyze-tap")
    async def analyze_tap(audio: UploadFile = File(...)) -> dict[str, Any]:
        data = await read_upload(audio, MAX_AUDIO_BYTES)
        try:
            result = analyze_ceramic_tap_wav(data)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail="Datos inválidos.") from exc
        return result.model_dump()

    @app.post("/api/v1/observations")
    async def create_observation(
        request: Request,
        observation_id: str = Form(...),
        unit_id: str = Form(...),
        room_code: str = Form(...),
        step_code: str = Form(...),
        site_id: str | None = Form(default=None),
        inspector_note: str = Form(default=""),
        acoustic_classification: AcousticClassification | None = Form(default=None),
        photo: UploadFile | None = File(default=None),
    ) -> JSONResponse:
        """Registra observación directa; contrato P1 es opcional (no bloquea P0)."""
        if site_id is None:
            site_id = cfg.site_id
        proto = _require_protocols()
        if not cfg.development and site_id != cfg.site_id:
            raise HTTPException(403, "Obra no autorizada.")
        if not SAFE_ID_RE.match(observation_id):
            raise HTTPException(status_code=422, detail="observation_id inválido.")
        step = find_step(proto, room_code, step_code)
        if step is None:
            raise HTTPException(
                status_code=422,
                detail=f"Paso '{step_code}' no existe en recinto '{room_code}'.",
            )
        contract = (
            match_contract_for_specialty(contracts, step.specialty)
            if contracts is not None
            else None
        )
        assignment = storage.get_site_assignment(site_id)

        photo_quality = None
        evidence_before_url = ""
        obs_visual_status: VisualValidationStatus = "aligned"
        obs_requires_recapture = False
        raw_photo = b""
        if photo is not None:
            raw_photo = await read_photo(photo, max_snapshot)
            try:
                photo_quality = evaluate_photo_quality(
                    raw_photo,
                    min_sharpness=proto.globals.min_sharpness_laplacian,
                    min_brightness=proto.globals.min_brightness,
                    max_brightness=proto.globals.max_brightness,
                )
            except Exception as exc:  # noqa: BLE001
                raise HTTPException(status_code=422, detail="Foto inválida. Usa una captura JPEG válida.") from exc
            if not photo_quality.is_acceptable:
                q_gate = build_alignment_payload(step=step, verdict="QUALITY", quality_issues=photo_quality.issues)
                return JSONResponse(status_code=422, content={**q_gate, "detail": q_gate["rejection_reason"]})
            if visual_service.enabled:
                relevance = await check_relevance_for_step(
                    raw_photo, step, room_code, (site_id, unit_id.strip().upper(), observation_id), proto
                )
                if relevance["verdict"] in ("QUALITY", "WRONG_OBJECT"):
                    return JSONResponse(status_code=422, content={**relevance, "detail": relevance["rejection_reason"]})
                if relevance["verdict"] == "UNAVAILABLE" and visual_service.remote_configured:
                    raise HTTPException(503, relevance["message"])
                if relevance["verdict"] in ("UNCERTAIN", "UNAVAILABLE"):
                    obs_visual_status = "pending_visual_verification"
                    obs_requires_recapture = True
            if not obs_requires_recapture:
                saved = vault.save_jpeg(f"{observation_id}_before", raw_photo)
                evidence_before_url = saved.relative_url

        visual_assessment = None
        if evidence_before_url and visual_service.enabled:
            refs = step_check_catalog(normative_checks_cfg, normative_catalog).get(step_code, [])
            visual_assessment = await visual_service.evaluate(raw_photo, step, refs)

        evaluation = vlm_analyzer.evaluate_finding(
            step=step,
            inspector_note=inspector_note,
            acoustic_classification=acoustic_classification,
            photo_quality=photo_quality,
        )
        now_iso = remediation_now().isoformat()
        obs = ObservationRecord(
            site_id=site_id,
            observation_id=observation_id,
            unit_id=unit_id.strip().upper(),
            room_code=room_code,
            step_code=step_code,
            specialty=step.specialty,
            subcontractor_id=contract.subcontractor_id if contract else "",
            contract_code=contract.contract_code if contract else "",
            clause_ref=contract.clause_ref if contract else "",
            sla_hours=contract.sla_hours if contract else 0,
            severity=step.severity,
            status="OPEN",
            summary=evaluation.summary,
            evidence_pending=("PHOTO" in step.required_evidence and not bool(evidence_before_url)) or obs_requires_recapture,
            visual_validation_status=obs_visual_status,
            requires_recapture=obs_requires_recapture,
            recommended_action=step.remediation_template,
            evidence_before_url=evidence_before_url,
            acoustic_classification=acoustic_classification,
            inspector_note=inspector_note,
            created_at=now_iso,
            delivery_status="PENDING_DISPATCH" if assignment else "PENDING_RECIPIENT",
            origin="FIELD_INSPECTION",
            review_status="PENDING_REVIEW",
            contract_match_verified=contract is not None,
        )

        stored, created = storage.insert_observation_atomic(
            record=obs,
            outbox_ttl_s=proto.globals.outbox_ttl_s,
            enqueue_outbox=True,
            outbox_initial_status="PENDING" if assignment else "PENDING_RECIPIENT",
            outbox_last_error=None if assignment else "Falta asignar encargado",
        )
        if created and assignment is not None:
            pending = [
                i for i in storage.list_pending_outbox() if i.observation_id == observation_id
            ]
            if pending:
                target_dispatcher = demo_dispatcher if _is_demo_request(request) or site_id == DEMO_SITE_ID else dispatcher
                target_dispatcher.dispatch_item(pending[0])
            stored = storage.get_observation(observation_id) or stored
            await hub.broadcast({"type": "observation.created", "observation": public_observation(stored.model_dump(), request)})

        unit_summary = storage.list_unit_summaries(unit_filter=stored.unit_id)
        handover = unit_summary[0].handover_status if unit_summary else "READY_FOR_HANDOVER"
        return JSONResponse(
            status_code=201 if created else 200,
            content={
                "created": created,
                "unit_handover_status": handover,
                "recipient_warning": None if assignment else "Falta asignar encargado",
                "photo_quality": photo_quality.model_dump() if photo_quality else None,
                "vlm_evaluation": evaluation.model_dump(),
                "visual_assessment": visual_assessment,
                "observation": public_observation(stored.model_dump(), request),
            },
        )

    @app.get("/api/v1/observations")
    async def list_observations(
        request: Request,
        unit_id: str | None = Query(default=None),
        subcontractor_id: str | None = Query(default=None),
        status: ObservationStatus | None = Query(default=None),
        include_seed: bool = Query(default=True),
    ) -> dict[str, Any]:
        items = storage.list_observations(
            unit_id=unit_id,
            subcontractor_id=subcontractor_id,
            status=status,
            include_seed=include_seed,
        )
        return {"count": len(items), "observations": [public_observation(i.model_dump(), request) for i in items]}

    @app.post("/api/v1/observations/{observation_id}/close")
    async def attach_closure_evidence(
        request: Request,
        observation_id: str,
        closure_note: str = Form(default=""),
        photo: UploadFile = File(...),
    ):
        """Adjunta foto posterior. NO cierra automáticamente ni libera la unidad."""
        proto = _require_protocols()
        existing = storage.get_observation(observation_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Observación no encontrada.")
        if not cfg.development and existing.site_id != cfg.site_id:
            raise HTTPException(status_code=403, detail="Obra no autorizada.")
        if existing.status == "VERIFIED_CLOSED":
            raise HTTPException(status_code=409, detail="La observación ya está cerrada por decisión humana.")

        raw_photo = await read_photo(photo, max_snapshot)
        try:
            quality = evaluate_photo_quality(
                raw_photo,
                min_sharpness=proto.globals.min_sharpness_laplacian,
                min_brightness=proto.globals.min_brightness,
                max_brightness=proto.globals.max_brightness,
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=422, detail="Foto de cierre inválida. Usa una captura JPEG válida.") from exc

        step = find_step(proto, existing.room_code, existing.step_code)
        alignment: dict[str, Any] | None = None
        if not quality.is_acceptable and step is not None:
            alignment = build_alignment_payload(step=step, verdict="QUALITY", quality_issues=quality.issues)
        elif quality.is_acceptable and visual_service.enabled and step is not None:
            alignment = await check_relevance_for_step(
                raw_photo, step, existing.room_code, (existing.site_id, existing.unit_id, observation_id), proto
            )
            if alignment["verdict"] == "UNAVAILABLE" and visual_service.remote_configured:
                raise HTTPException(503, alignment["message"])

        semantic_rejected = alignment is not None and alignment["verdict"] in ("QUALITY", "WRONG_OBJECT", "UNCERTAIN", "UNAVAILABLE")
        verification = vlm_analyzer.verify_closure(
            closure_note=closure_note,
            photo_quality=quality,
            has_before_photo=bool(existing.evidence_before_url),
        )
        if not quality.is_acceptable or semantic_rejected:
            reason_note = (alignment or {}).get("rejection_reason") or "Foto posterior insuficiente o no corresponde al elemento; repite la captura."
            if verification.approved:
                verification = verification.model_copy(update={"approved": False, "confidence": 0.0, "notes": reason_note})
            val_status = (
                "pending_visual_verification"
                if (alignment or {}).get("verdict") in ("UNCERTAIN", "UNAVAILABLE")
                else "rejected_evidence"
            )
            updated = storage.update_observation_closure(
                observation_id=observation_id,
                new_status="REJECTED_CLOSURE",
                review_status="PENDING_REVIEW",
                evidence_after_url=existing.evidence_after_url,
                closure_note=closure_note,
                closed_at=None,
                visual_validation_status=val_status,
            )
            assert updated is not None
            unit_summary = storage.list_unit_summaries(unit_filter=updated.unit_id)
            handover = unit_summary[0].handover_status if unit_summary else "READY_FOR_HANDOVER"
            await hub.broadcast(
                {"type": "observation.updated", "observation": public_observation(updated.model_dump(), request), "unit_handover_status": handover}
            )
            return JSONResponse(
                status_code=422,
                content={
                    **(alignment or {"aligned": False, "rejection_reason": reason_note, "visual_validation_status": val_status}),
                    "detail": reason_note,
                    "verification": verification.model_dump(),
                    "photo_quality": quality.model_dump(),
                    "unit_handover_status": handover,
                    "auto_closed": False,
                    "observation": public_observation(updated.model_dump(), request),
                },
            )

        key = hashlib.sha256(observation_id.encode() + b"\0" + raw_photo).hexdigest()[:32]
        saved = vault.save_jpeg(f"after_{key}", raw_photo)
        updated = storage.update_observation_closure(
            observation_id=observation_id,
            new_status="CLOSURE_SUBMITTED" if verification.approved else "REJECTED_CLOSURE",
            review_status="CLOSURE_EVIDENCE_ATTACHED" if verification.approved else "PENDING_REVIEW",
            evidence_after_url=saved.relative_url if verification.approved else existing.evidence_after_url,
            closure_note=closure_note,
            closed_at=None,
            visual_validation_status="aligned" if verification.approved else "rejected_evidence",
        )
        assert updated is not None
        unit_summary = storage.list_unit_summaries(unit_filter=updated.unit_id)
        handover = unit_summary[0].handover_status if unit_summary else "READY_FOR_HANDOVER"
        await hub.broadcast(
            {
                "type": "observation.updated",
                "observation": public_observation(updated.model_dump(), request),
                "unit_handover_status": handover,
            }
        )
        return {
            "verification": verification.model_dump(),
            "photo_quality": quality.model_dump(),
            "unit_handover_status": handover,
            "auto_closed": False,
            "observation": public_observation(updated.model_dump(), request),
        }

    @app.post("/api/v1/observations/{observation_id}/review")
    async def review_observation_human(
        request: Request,
        observation_id: str,
        payload: HumanReviewDecision,
        x_actor_role: str | None = Depends(trusted_role),
    ) -> dict[str, Any]:
        """Decisión humana autorizada para cerrar o reabrir una observación."""
        if not cfg.development:
            payload.actor_id = request.state.account["actor_id"]
            payload.actor_role = request.state.account["role"]
        if payload.actor_role not in AUTHORIZED_REVIEW_ROLES:
            raise HTTPException(
                status_code=403,
                detail="Solo QUALITY_LEAD o SITE_MANAGER pueden cerrar o reabrir hallazgos.",
            )
        if x_actor_role is not None and x_actor_role not in AUTHORIZED_REVIEW_ROLES:
            raise HTTPException(
                status_code=403,
                detail="Encabezado X-Actor-Role no autorizado para cerrar o reabrir hallazgos.",
            )
        existing = storage.get_observation(observation_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Observación no encontrada.")
        if not cfg.development and existing.site_id != cfg.site_id:
            raise HTTPException(status_code=403, detail="Obra no autorizada.")
        try:
            updated = storage.record_human_review(
                observation_id=observation_id,
                decision=payload.decision,
                actor_id=payload.actor_id,
                rationale=payload.rationale,
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if updated is None:
            raise HTTPException(status_code=404, detail="Observación no encontrada.")
        unit_summary = storage.list_unit_summaries(unit_filter=updated.unit_id)
        handover = unit_summary[0].handover_status if unit_summary else "READY_FOR_HANDOVER"
        await hub.broadcast(
            {
                "type": "observation.reviewed",
                "observation": updated.model_dump(),
                "unit_handover_status": handover,
            }
        )
        return {
            "unit_handover_status": handover,
            "observation": updated.model_dump(),
        }

    # --- Agente de soluciones y planificación (humano en el ciclo) ---

    def _remediation_context(observation_id: str) -> tuple[ObservationRecord, Any]:
        obs = storage.get_observation(observation_id)
        if obs is None:
            raise HTTPException(status_code=404, detail="Observación no encontrada.")
        step = find_step(protocols, obs.room_code, obs.step_code) if protocols else None
        return obs, step

    @app.get("/api/v1/observations/{observation_id}/remediation/options")
    async def get_remediation_options(
        observation_id: str, start_at: datetime | None = Query(default=None)
    ) -> dict[str, Any]:
        """Propone 2-3 soluciones. No decide: una persona autorizada debe elegir."""
        obs, step = _remediation_context(observation_id)
        proposal = await remediation_service.propose(
            obs, step, start_at or remediation_now()
        )
        return {
            "proposal": proposal.model_dump(),
            "decision": obs.remediation_decision,
        }

    @app.post("/api/v1/reports/{report_id}/proposals/{observation_id}/send-telegram")
    async def request_resolution(
        request: Request, report_id: str, observation_id: str
    ) -> dict[str, str]:
        """Solicitud del encargado. No registra una decisión ni modifica el hallazgo."""
        if _is_demo_request(request):
            raise HTTPException(409, "Modo demo: envío externo a Telegram deshabilitado.")
        report = storage.get_report(report_id)
        if report is None or report.site_id != cfg.site_id:
            raise HTTPException(404, "Informe fuera de esta obra.")
        if report.site_id == DEMO_SITE_ID:
            raise HTTPException(409, "Modo demo: envío externo a Telegram deshabilitado.")
        destination = _telegram_destination(report)
        if (
            cfg.offline_mode
            or cfg.telegram_dry_run
            or not destination
            or not isinstance(channel, TelegramHttpChannel)
            or not channel.is_enabled()
        ):
            raise HTTPException(409, "Telegram deshabilitado.")
        if report.delivery_status != "ALERT_SENT" or report.telegram_destination != destination:
            raise HTTPException(409, "Enviar primero el informe a este chat.")
        finding = next((f for f in report.findings if f.get("observation_id") == observation_id), None)
        if not finding or finding.get("review_status") == "CLOSED_BY_HUMAN":
            raise HTTPException(409, "El informe no incluye ese hallazgo abierto.")

        def validate() -> None:
            assignment = storage.get_site_assignment(report.site_id)
            obs = storage.get_observation(observation_id)
            if (
                not assignment
                or not report.recipient_channel
                or assignment.manager_channel != report.recipient_channel
                or assignment.manager_name != report.recipient_name
            ):
                raise HTTPException(409, "Verificar el encargado y emitir un nuevo informe.")
            if (
                not obs
                or obs.site_id != report.site_id
                or obs.session_id != report.session_id
                or obs.unit_id != report.unit_id
                or obs.review_status == "CLOSED_BY_HUMAN"
                or obs.status == "VERIFIED_CLOSED"
                or obs.remediation_decision
            ):
                raise HTTPException(409, "Revisar estado o plan del hallazgo en Águila.")

        validate()
        reply = await get_remediation_options(observation_id, start_at=None)
        caption, document = proposal_document(report, finding, reply["proposal"])
        validate()
        state = storage.proposal_delivery(report_id, observation_id, destination)
        if state == "STALE":
            raise HTTPException(409, "Verificar la entrega del informe.")
        if state != "RESERVED":
            return {"outcome": state, "duplicate": "yes"}
        result = await asyncio.to_thread(channel.send_proposal, caption, document)
        storage.proposal_delivery(report_id, observation_id, destination, result.outcome)
        return {"outcome": result.outcome}

    @app.post("/api/v1/observations/{observation_id}/remediation/plan")
    async def choose_remediation_option(
        request: Request,
        observation_id: str,
        payload: RemediationChoiceRequest,
        x_actor_role: str | None = Depends(trusted_role),
    ) -> dict[str, Any]:
        """Registra la opción que eligió una persona y devuelve recursos, presupuesto y plazos."""
        if not cfg.development:
            payload.actor_id = request.state.account["actor_id"]
            payload.actor_role = request.state.account["role"]
        if payload.actor_role not in AUTHORIZED_REVIEW_ROLES or (
            x_actor_role is not None and x_actor_role not in AUTHORIZED_REVIEW_ROLES
        ):
            raise HTTPException(
                status_code=403,
                detail="Solo QUALITY_LEAD o SITE_MANAGER pueden elegir la solución de un hallazgo.",
            )
        obs, step = _remediation_context(observation_id)
        try:
            plan, engine = await remediation_service.plan(
                obs, step, payload.option_id, payload.start_at or remediation_now()
            )
        except KeyError as exc:
            raise HTTPException(status_code=422, detail="Opción de solución no válida.") from exc
        decision = RemediationDecision(
            option_id=payload.option_id,
            chosen_by=payload.actor_id,
            chosen_role=payload.actor_role,
            chosen_at=remediation_now().isoformat(),
            rationale=payload.rationale,
            engine=engine,  # type: ignore[arg-type]
            plan=plan,
        )
        updated = storage.record_remediation_decision(observation_id, decision.model_dump())
        assert updated is not None
        await hub.broadcast({"type": "observation.updated", "observation": updated.model_dump()})
        return {"decision": decision.model_dump(), "observation": updated.model_dump()}

    @app.get("/api/v1/observations/{observation_id}/remediation/plan")
    async def get_remediation_plan(observation_id: str) -> dict[str, Any]:
        obs, _ = _remediation_context(observation_id)
        if not obs.remediation_decision:
            raise HTTPException(status_code=404, detail="Aún no se elige una solución.")
        return {"decision": obs.remediation_decision}

    @app.post("/api/v1/observations/{observation_id}/normative-review")
    async def review_observation_normative(
        request: Request,
        observation_id: str,
        payload: NormativeReviewDecision,
        x_actor_role: str | None = Depends(trusted_role),
    ) -> dict[str, Any]:
        """Un humano autorizado confirma o descarta la sugerencia del examen normativo."""
        if not cfg.development:
            payload.actor_id = request.state.account["actor_id"]
            payload.actor_role = request.state.account["role"]
        if payload.actor_role not in AUTHORIZED_REVIEW_ROLES or (
            x_actor_role is not None and x_actor_role not in AUTHORIZED_REVIEW_ROLES
        ):
            raise HTTPException(
                status_code=403,
                detail="Solo QUALITY_LEAD o SITE_MANAGER revisan el examen normativo.",
            )
        current = storage.get_observation(observation_id)
        if current is None:
            raise HTTPException(status_code=404, detail="Observación no encontrada.")
        if not current.normative_checks:
            raise HTTPException(status_code=422, detail="El hallazgo no tiene examen normativo.")
        updated = storage.record_normative_review(
            observation_id=observation_id,
            decision=payload.decision,
            actor_id=payload.actor_id,
            rationale=payload.rationale,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail="Observación no encontrada.")
        await hub.broadcast({"type": "observation.normative_reviewed", "observation": updated.model_dump()})
        return {"observation": updated.model_dump(), "normative_exam": exam_envelope(checks_version)}

    @app.get("/api/v1/evidence/{file_id}.{ext}")
    async def get_evidence(file_id: str, ext: str) -> FileResponse:
        try:
            target = vault.resolve_safe_path(file_id, ext=ext)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Datos inválidos.") from exc
        if not target.exists():
            raise HTTPException(status_code=404, detail="Evidencia no encontrada.")
        media = "image/jpeg" if ext == "jpg" else "audio/wav"
        return FileResponse(path=target, media_type=media)

    @app.get("/api/v1/units")
    async def list_units() -> dict[str, Any]:
        units = storage.list_unit_summaries()
        return {"count": len(units), "units": [u.model_dump() for u in units]}

    @app.get("/api/v1/subcontractors/scorecard")
    async def get_scorecards() -> dict[str, Any]:
        cont = _require_contracts()
        all_obs = storage.list_observations(include_seed=True)
        grouped = storage.list_inspected_units_by_subcontractor()
        cards = [
            scorer.evaluate(
                contract=contract,
                inspected_units=grouped.get(contract.subcontractor_id, set()),
                observations=all_obs,
            )
            for contract in cont.contracts
        ]
        return {
            "contracts_version": cont.contracts_version,
            "scorecards": [c.model_dump() for c in cards],
            "note": "Módulo complementario de calidad histórica (no mide completitud contractual).",
        }

    @app.get("/api/v1/agent/status")
    async def get_agent_status() -> dict[str, Any]:
        return {
            **agent_service.status(),
            "image_model": visual_service.model if visual_service.enabled and visual_service.remote_configured else None,
            "report_agent": foundry.agent_label("report") if foundry and foundry.configured else None,
        }

    @app.post("/api/v1/agent/turn")
    async def post_agent_turn(
        transcript_text: str = Form(default="", max_length=4000),
        session_id: str = Form(default="", max_length=100),
        instance_id: str = Form(default="", max_length=160),
        photo_status: str = Form(default="", max_length=64),
        photo: UploadFile | None = File(default=None),
        photos: list[UploadFile] | None = File(default=None),
        tap_comparison: str = Form(default="", max_length=64),
        tap_summary: str = Form(default="", max_length=500),
        audio: UploadFile | None = File(default=None),
    ) -> dict[str, Any]:
        encoded_images: list[str] = []
        active = None
        state_summary: dict[str, Any] = {
            "photo_status": photo_status,
            "tap_comparison": tap_comparison,
        }
        if tap_summary.strip():
            state_summary["tap_summary"] = tap_summary.strip()[:500]
        if session_id:
            session = storage.get_session(session_id)
            if session is not None:
                controls = storage.list_control_instances(session_id)
                metrics = compute_session_metrics(controls)
                state_summary.update(
                    {
                        "unit_id": session.unit_id,
                        "applicable_a": metrics.applicable_a,
                        "evaluated_e": metrics.evaluated_e,
                        "pending_p": metrics.pending_p,
                    }
                )
                active = next(
                    (c for c in controls if c.instance_id == instance_id),
                    select_next_control(controls),
                )
                if active is not None:
                    state_summary.update(
                        {
                            "room_code": active.room_code,
                            "step_code": active.step_code,
                            "step_title": active.title,
                            "voice_prompt": active.voice_prompt,
                            "tolerance_ref": active.tolerance_ref,
                        }
                    )
        uploaded_photos: list[UploadFile] = []
        if photo is not None:
            uploaded_photos.append(photo)
        if photos:
            uploaded_photos.extend(photos)
        if len(uploaded_photos) > MAX_PHOTOS_PER_TURN:
            raise HTTPException(422, f"Máximo {MAX_PHOTOS_PER_TURN} fotos por consulta.")
        if uploaded_photos:
            if not instance_id or active is None or active.instance_id != instance_id:
                raise HTTPException(422, "La foto requiere el control exacto de la visita.")
            if not (visual_service.enabled and visual_service.remote_configured):
                raise HTTPException(503, "Visión no habilitada. No se envió la foto al modelo.")
            raw_photos: list[bytes] = []
            for p_file in uploaded_photos:
                raw = await read_photo(p_file, max_snapshot)
                if not check_chat_photo(raw, _require_protocols().globals):
                    raise HTTPException(422, "Foto insuficiente. Repite la captura con buena luz y enfoque.")
                raw_photos.append(raw)
            max_dim = 768 if len(raw_photos) > 1 else 1280
            encoded_images = [clean_image(r, max_dim=max_dim) for r in raw_photos]
            state_summary["photo_status"] = (
                "ATTACHED" if len(encoded_images) == 1 else f"ATTACHED_{len(encoded_images)}"
            )
        audio_bytes = await read_upload(audio, MAX_AUDIO_BYTES) if audio is not None else None
        filename = (audio.filename or "voice.webm") if audio is not None else "voice.webm"
        result = await agent_service.handle_turn(
            transcript_text=transcript_text,
            audio_bytes=audio_bytes,
            audio_filename=filename,
            state_summary=state_summary,
            images=encoded_images or None,
            image_model=visual_service.model if encoded_images else None,
        )
        if encoded_images and not result.image_model:
            # Never interpret a failed photo question as a command to mutate the visit.
            return result.model_copy(update={
                "speech_reply": "No se pudo analizar la foto. Reintenta o continúa la revisión manual.",
                "action": "NONE", "args": {}, "requires_confirmation": False,
            }).model_dump()
        return result.model_dump()

    @app.post("/api/v1/reports/reception")
    async def create_reception_report(
        body: ReceptionReportRequest | None = None,
    ) -> dict[str, Any]:
        proto = _require_protocols()
        cont = _require_contracts()
        req = body or ReceptionReportRequest()
        builder = ReceptionReportBuilder(storage=storage, protocols=proto, contracts=cont)
        return builder.build(unit_filter=req.unit_id).model_dump()

    @app.websocket("/ws/live")
    async def websocket_live(ws: WebSocket) -> None:
        if not cfg.development:
            await ws.close(code=1008)
            return
        await hub.connect(ws)
        try:
            while True:
                await ws.receive_text()
        except WebSocketDisconnect:
            hub.disconnect(ws)

    # Servir PWA compilada si existe frontend/dist/index.html
    dist_dir = cfg.frontend_dist_dir.resolve()
    if (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

        no_cache_headers = {"Cache-Control": "no-cache, no-store, must-revalidate"}

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str) -> FileResponse:
            if not cfg.development and full_path in {"docs", "redoc", "openapi.json", "docs/oauth2-redirect"}:
                raise HTTPException(status_code=404, detail="Ruta no encontrada.")
            if full_path.startswith(("api/", "ws/")):
                raise HTTPException(status_code=404, detail="Ruta API no encontrada.")
            candidate = (dist_dir / full_path).resolve()
            if full_path and dist_dir in candidate.parents and candidate.is_file():
                if full_path == "sw.js":
                    return FileResponse(path=candidate, headers=no_cache_headers)
                return FileResponse(path=candidate)
            return FileResponse(path=dist_dir / "index.html", headers=no_cache_headers)

    return app
