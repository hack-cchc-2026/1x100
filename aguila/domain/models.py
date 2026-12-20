"""Modelos tipados del dominio de inspección de terminaciones y contratos (Rev. 3)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CaptureMode = Literal[
    "AUDIO_TAP_AND_PHOTO",
    "PHOTO_VLM",
    "GUIDED_PHYSICAL_AND_PHOTO",
]
LocalComparison = Literal["SIMILAR", "DIFFERENT", "NO_REFERENCE"]
# Decisión del inspector sobre la sugerencia del golpe (la persona confirma; la app sugiere).
TapDecision = Literal["ACCEPTED", "REJECTED"]
EvidenceKind = Literal["AUDIO_TAP", "PHOTO", "PHYSICAL_CONFIRM"]
Specialty = Literal[
    "REVESTIMIENTOS",
    "GASFITERIA_SELLOS",
    "ELECTRICIDAD",
    "MUEBLES_TERMINACIONES",
    "TERMINACIONES_GENERALES",
]
Severity = Literal["CRITICAL", "HIGH"]
ObservationStatus = Literal[
    "OPEN",
    "CLOSURE_SUBMITTED",
    "VERIFIED_CLOSED",
    "REJECTED_CLOSURE",
]
ReviewStatus = Literal[
    "PENDING_REVIEW",
    "UNDER_REMEDIATION",
    "CLOSURE_EVIDENCE_ATTACHED",
    "CLOSED_BY_HUMAN",
    "REOPENED",
]
ControlState = Literal[
    "PENDING",
    "DEFERRED",
    "INCOMPLETE",
    "CONFORMANT",
    "OBSERVED",
    "NOT_APPLICABLE",
]
SessionStatus = Literal[
    "IN_PROGRESS",
    "PAUSED",
    "PARTIAL_SUBMITTED",
    "COMPLETED",
]
ReportState = Literal["PARTIAL", "COMPLETE"]
ActorRole = Literal[
    "INSPECTOR",
    "SUBCONTRACTOR",
    "QUALITY_LEAD",
    "SITE_MANAGER",
    "PROCUREMENT",
    "ADMIN",
]
UnitHandoverStatus = Literal["READY_FOR_HANDOVER", "BLOCKED_FOR_HANDOVER"]
CertaintyLevel = Literal["BAJA", "MEDIA", "ALTA"]
RehireRecommendation = Literal[
    "RECONTRATAR",
    "CON_CONDICIONES",
    "NO_RECONTRATAR",
    "MUESTRA_INSUFICIENTE",
]
AcousticClassification = Literal[
    "HOLLOW_SUSPECTED",
    "SOLID_LIKELY",
    "INCONCLUSIVE_NOISE",
]
DeliveryStatus = Literal[
    "ALERT_SENT",
    "PENDING_DISPATCH",
    "PENDING_RECIPIENT",
    "DELIVERY_FAILED",
    "DELIVERY_UNCERTAIN",
    "EXPIRED_OFFLINE",
    "LOCAL_ONLY",
]
VisualValidationStatus = Literal[
    "pending_sync",
    "aligned",
    "rejected_evidence",
    "pending_visual_verification",
]


class ProtocolGlobals(BaseModel):
    """Parámetros globales de calidad de captura, evidencia y outbox."""

    model_config = ConfigDict(extra="forbid")

    max_snapshot_bytes: int = Field(gt=0)
    outbox_ttl_s: float = Field(gt=0.0)
    min_sharpness_laplacian: float = Field(ge=0.0)
    min_brightness: float = Field(ge=0.0, le=255.0)
    max_brightness: float = Field(ge=0.0, le=255.0)
    notified_channel_default: str = Field(min_length=1)


class SiteAssignment(BaseModel):
    """Encargado de obra asignado como destinatario primario de informes y avisos."""

    model_config = ConfigDict(extra="forbid")

    site_id: str = Field(min_length=1)
    site_name: str = Field(min_length=1)
    manager_name: str = Field(min_length=1)
    manager_channel: str = Field(min_length=1)


class InspectionStepDefinition(BaseModel):
    """Paso guiado individual basado en el Manual de Tolerancias CDT/CChC."""

    model_config = ConfigDict(extra="forbid")

    step_code: str = Field(min_length=1)
    order: int = Field(default=1, ge=1)
    title: str = Field(min_length=1)
    capture_mode: CaptureMode
    required_evidence: list[EvidenceKind] = Field(default_factory=lambda: ["PHOTO"])
    specialty: Specialty
    severity: Severity
    voice_prompt: str = Field(min_length=1)
    tolerance_ref: str = Field(min_length=1)
    remediation_template: str = Field(min_length=1)


class RoomProtocol(BaseModel):
    """Conjunto de pasos guiados para un recinto de la unidad."""

    model_config = ConfigDict(extra="forbid")

    room_name: str = Field(min_length=1)
    steps: list[InspectionStepDefinition] = Field(min_length=1)


class InspectionProtocolsConfig(BaseModel):
    """Configuración versionada de protocolos de inspección CChC."""

    model_config = ConfigDict(extra="forbid")

    protocol_version: str = Field(min_length=1)
    project_name: str = Field(min_length=1)
    globals: ProtocolGlobals
    site_assignments: dict[str, SiteAssignment] = Field(default_factory=dict)
    rooms: dict[str, RoomProtocol]


class SubcontractorContract(BaseModel):
    """Contrato activo de un subcontratista de terminaciones."""

    model_config = ConfigDict(extra="forbid")

    subcontractor_id: str = Field(min_length=1)
    company_name: str = Field(min_length=1)
    contract_code: str = Field(min_length=1)
    specialties: list[Specialty] = Field(min_length=1)
    clause_ref: str = Field(min_length=1)
    sla_hours: int = Field(gt=0)
    retention_pct: float = Field(ge=0.0, le=100.0)
    payment_state_ref_clp: int = Field(ge=0)
    contact_channel: str = Field(min_length=1)


class ContractsConfig(BaseModel):
    """Configuración versionada de contratos activos de obra."""

    model_config = ConfigDict(extra="forbid")

    contracts_version: str = Field(min_length=1)
    contracts: list[SubcontractorContract] = Field(min_length=1)


class AcousticTapResult(BaseModel):
    """Resultado determinista del análisis FFT de golpe acústico en cerámica."""

    model_config = ConfigDict(extra="forbid")

    classification: AcousticClassification
    low_band_ratio: float = Field(ge=0.0, le=1.0)
    spectral_centroid_hz: float = Field(ge=0.0)
    rms_energy: float = Field(ge=0.0)
    duration_s: float = Field(ge=0.0)
    sample_rate_hz: int = Field(gt=0)
    confidence: float = Field(ge=0.0, le=1.0)
    clipping_detected: bool = False
    guidance_message: str


class PhotoQualityResult(BaseModel):
    """Control de nitidez e iluminación on-device previo a sincronización VLM."""

    model_config = ConfigDict(extra="forbid")

    is_acceptable: bool
    sharpness_laplacian: float = Field(ge=0.0)
    mean_brightness: float = Field(ge=0.0, le=255.0)
    issues: list[str] = Field(default_factory=list)


class VlmFindingEvaluation(BaseModel):
    """Salida estructurada del analizador VLM (o fallback offline determinista)."""

    model_config = ConfigDict(extra="forbid")

    source: Literal["OFFLINE_DETERMINISTIC", "LIVE_VLM"]
    defect_confirmed: bool
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str
    limitations_note: str


class ClosureVerificationResult(BaseModel):
    """Resultado de verificación técnica de evidencia posterior (no cierra sola)."""

    model_config = ConfigDict(extra="forbid")

    source: Literal["OFFLINE_DETERMINISTIC", "LIVE_VLM"]
    approved: bool
    confidence: float = Field(ge=0.0, le=1.0)
    notes: str


class PlanRoom(BaseModel):
    """Recinto físico confirmado y protocolo que se le aplica."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    label: str = Field(min_length=1, max_length=100)
    page: int = Field(ge=1, le=40)
    room_code: str = Field(min_length=1, max_length=80)


class InspectionPlan(BaseModel):
    """Alcance revisado en el dispositivo sin transferir el PDF original."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    filename: str = Field(min_length=1, max_length=255)
    revision: str = Field(min_length=1, max_length=60)
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    confirmed: Literal[True]
    protocol_version: str = Field(min_length=1, max_length=64)
    rooms: list[PlanRoom] = Field(min_length=1, max_length=100)


class ObservationRecord(BaseModel):
    """Registro trazable de observación de calidad (contrato P1 opcional)."""

    model_config = ConfigDict(extra="forbid")

    observation_id: str
    site_id: str | None = None
    unit_id: str
    room_code: str
    room_label: str | None = None
    step_code: str
    specialty: Specialty
    subcontractor_id: str = ""
    contract_code: str = ""
    clause_ref: str = ""
    sla_hours: int = 0
    severity: Severity
    status: ObservationStatus
    summary: str
    recommended_action: str
    evidence_before_url: str = ""
    evidence_after_url: str = ""
    acoustic_classification: AcousticClassification | None = None
    local_comparison: LocalComparison | None = None
    reference_id: str | None = None
    tap_decision: TapDecision | None = None
    inspector_note: str = ""
    closure_note: str = ""
    created_at: str
    closed_at: str | None = None
    delivery_status: DeliveryStatus = "LOCAL_ONLY"
    origin: Literal["FIELD_INSPECTION", "SEED_SYNTHETIC"] = "FIELD_INSPECTION"
    session_id: str | None = None
    instance_id: str | None = None
    review_status: ReviewStatus = "PENDING_REVIEW"
    evidence_pending: bool = False
    contract_match_verified: bool = False
    reviewed_by: str | None = None
    reviewed_at: str | None = None
    review_decision_note: str = ""
    # Examen normativo de referencia al momento del hallazgo y su revisión humana.
    normative_checks: list[dict[str, object]] = Field(default_factory=list)
    normative_review: dict[str, object] | None = None
    # Plan de solución elegido por una persona (ver aguila/domain/remediation.py).
    remediation_decision: dict[str, Any] | None = None
    visual_validation_status: VisualValidationStatus | None = None
    requires_recapture: bool = False


class ControlInstance(BaseModel):
    """Instancia congelada de un control esperado dentro de una sesión."""

    model_config = ConfigDict(extra="forbid")

    instance_id: str
    session_id: str
    room_code: str
    room_label: str | None = None
    step_code: str
    room_index: int = 0
    step_order: int = 1
    title: str
    physical_element: str = "GENERAL"
    capture_mode: CaptureMode
    required_evidence: list[EvidenceKind] = Field(default_factory=lambda: ["PHOTO"])
    specialty: Specialty
    severity: Severity
    voice_prompt: str
    tolerance_ref: str
    remediation_template: str
    is_applicable: bool = True
    na_reason: str = ""
    control_state: ControlState = "PENDING"
    provided_evidence: list[EvidenceKind] = Field(default_factory=list)
    evidence_urls: dict[str, str] = Field(default_factory=dict)
    latest_attempt_id: str | None = None
    deferred_reason: str = ""
    exception_authorized_by: str = ""
    # Último examen normativo de referencia del control (sugerencias, no dictamen).
    normative_checks: list[dict[str, object]] = Field(default_factory=list)
    # Último golpe comparado con la referencia y la decisión del inspector.
    acoustic_check: dict[str, object] | None = None
    visual_validation_status: VisualValidationStatus | None = None
    requires_recapture: bool = False
    visual_rejection: dict[str, object] | None = None
    updated_at: str


class ControlAttempt(BaseModel):
    """Intento inmutable de evaluación sobre un control esperado."""

    model_config = ConfigDict(extra="forbid")

    attempt_id: str
    instance_id: str
    attempt_no: int = Field(ge=1)
    actor_id: str
    captured_at_local: str
    evaluation_outcome: ControlState
    evidence_ids: list[str] = Field(default_factory=list)
    ai_indication: dict[str, object] = Field(default_factory=dict)
    human_confirmation_text: str = ""
    reason: str = ""
    content_sha256: str


class InspectionSession(BaseModel):
    """Sesión persistente de inspección con alcance inicial congelado."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    site_id: str
    unit_id: str
    room_codes: list[str]
    plan: InspectionPlan | None = None
    protocol_version: str
    inspector_id: str
    status: SessionStatus = "IN_PROGRESS"
    created_at: str
    updated_at: str


class SessionMetrics(BaseModel):
    """Métricas deterministas exactas de Revisión 3 §3."""

    model_config = ConfigDict(extra="forbid")

    applicable_a: int = Field(ge=0)
    not_applicable_na: int = Field(ge=0)
    conformant_c: int = Field(ge=0)
    observed_o: int = Field(ge=0)
    evaluated_e: int = Field(ge=0)
    pending_p: int = Field(ge=0)
    completeness_pct: float | None
    completeness_label: str
    compliance_pct: float | None
    compliance_label: str


class ReportOrganization(BaseModel):
    """Orden editorial validado, separado de las métricas y decisiones humanas."""

    engine: Literal["AZURE_FOUNDRY", "DETERMINISTIC_FALLBACK"]
    agent_version: str | None = None
    ordered_observation_ids: list[str] = Field(default_factory=list)
    ordered_pending_ids: list[str] = Field(default_factory=list)


class ReportRenderSnapshot(BaseModel):
    """Datos que alimentaron una versión emitida, sin presupuestos de reparación."""

    site_name: str
    handover_status: UnitHandoverStatus
    controls: list[ControlInstance]
    observations: list[ObservationRecord]


class InspectionReportVersion(BaseModel):
    """Versión inmutable del informe entregado al encargado de obra."""

    model_config = ConfigDict(extra="forbid")

    report_id: str
    session_id: str
    version_no: int = Field(ge=1)
    report_state: ReportState
    site_id: str
    unit_id: str
    room_codes: list[str]
    plan: InspectionPlan | None = None
    inspector_id: str
    protocol_version: str
    recipient_name: str | None
    recipient_channel: str | None
    recipient_warning: str | None
    metrics: SessionMetrics
    omitted_controls: list[dict[str, object]]
    findings: list[dict[str, object]]
    scope_limitation_note: str
    delivery_status: DeliveryStatus
    created_at: str
    # Examen normativo de referencia por control (reglas en borrador, no dictamen).
    normative_exam: list[dict[str, object]] = Field(default_factory=list)
    normative_summary: dict[str, int] = Field(default_factory=dict)
    normative_notice: str | None = None
    # Golpe por control: sugerencia comparada con la referencia y decisión del inspector.
    acoustic_exam: list[dict[str, object]] = Field(default_factory=list)
    acoustic_notice: str | None = None
    telegram_destination: str | None = None
    proposal_deliveries: dict[str, str] = Field(default_factory=dict)
    organization: ReportOrganization | None = None
    render_snapshot: ReportRenderSnapshot | None = None

    def public_payload(self) -> dict[str, Any]:
        # The frozen render facts stay in server storage, not in every mobile snapshot.
        return self.model_dump(exclude={"render_snapshot"})


class HumanReviewDecision(BaseModel):
    """Decisión humana autorizada sobre un hallazgo pendiente de revisión."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["APPROVE_CLOSE", "REOPEN"]
    actor_id: str = Field(min_length=1, max_length=120)
    actor_role: ActorRole
    rationale: str = Field(min_length=1, max_length=500)


class NormativeReviewDecision(BaseModel):
    """Decisión humana sobre la sugerencia del examen normativo de un hallazgo."""

    model_config = ConfigDict(extra="forbid")

    decision: Literal["CONFIRMA", "DESCARTA"]
    actor_id: str = Field(min_length=1, max_length=120)
    actor_role: ActorRole
    rationale: str = Field(min_length=1, max_length=500)


class SubcontractorScorecard(BaseModel):
    """Índice auditable de recontratación (conservado fuera del recorrido P0)."""

    model_config = ConfigDict(extra="forbid")

    subcontractor_id: str
    company_name: str
    contract_code: str
    clause_ref: str
    sample_size_n: int
    total_observations: int
    open_observations: int
    open_critical_observations: int
    first_time_right_rate: float
    sla_compliance_rate: float
    recurrence_rate: float
    score: float
    certainty_level: CertaintyLevel
    recommendation: RehireRecommendation
    suggested_retention_clp: int
    retention_pct: float
    rationale: str


class UnitStatusSummary(BaseModel):
    """Estado de aptitud para entrega de una unidad/departamento."""

    model_config = ConfigDict(extra="forbid")

    unit_id: str
    handover_status: UnitHandoverStatus
    total_observations: int
    open_observations: int
    open_critical_observations: int
    blocking_observation_ids: list[str]


class ReceptionReport(BaseModel):
    """Acta consolidada previa (conservada como módulo complementario)."""

    model_config = ConfigDict(extra="forbid")

    generated_at: str
    project_name: str
    protocol_version: str
    contracts_version: str
    unit_filter: str | None
    units: list[UnitStatusSummary]
    open_observations: list[ObservationRecord]
    scorecards: list[SubcontractorScorecard]
    total_suggested_retention_clp: int
    phase_2_drone_roadmap: list[str]
