import type { InspectionPlan } from "./lib/planRooms";

export type EvidenceKind = "AUDIO_TAP" | "PHOTO" | "PHYSICAL_CONFIRM";
export type ControlState =
  | "PENDING"
  | "DEFERRED"
  | "INCOMPLETE"
  | "CONFORMANT"
  | "OBSERVED"
  | "NOT_APPLICABLE";
export type SyncState =
  | "PENDING"
  | "SYNCING"
  | "CONFIRMED"
  | "CONFLICT"
  | "RETRY_WAIT"
  | "AUTH_REQUIRED"
  | "NEEDS_REVIEW"
  | "DEAD_LETTER";

export interface SiteAssignment {
  site_id: string;
  site_name: string;
  manager_name: string;
  manager_channel: string;
}

export interface StepDef {
  step_code: string;
  order: number;
  title: string;
  capture_mode: string;
  required_evidence: EvidenceKind[];
  specialty: string;
  severity: "CRITICAL" | "HIGH";
  voice_prompt: string;
  tolerance_ref: string;
  remediation_template: string;
}

export type NormativeOutcome = "CUMPLE" | "NO_CUMPLE" | "REQUIERE_REVISION" | "NO_APLICA";

export interface NormativeMeasureSpec {
  key: string;
  label: string;
  unit: string;
  comparator: "min" | "max" | "target" | "range";
  limit: number;
  limit_max?: number | null;
  /** Ancho del tramo "en el límite" (±). 0: solo dos tramos. */
  margen?: number;
}

/** Respuesta de un toque: bajo / medio (en el límite) / sobre, o Sí/No en valor fijo. */
export type NormativeTramo = "bajo" | "medio" | "sobre" | "si" | "no";

/** Regla del catálogo que se contrasta en un paso (examen normativo de referencia). */
export interface NormativeCheckDef {
  rule_id: string;
  revision: number;
  source_id: string;
  article: string;
  metodo: string;
  aplica_si: string;
  requisito: string;
  evidencia_requerida: string;
  is_draft: boolean;
  guia: string;
  parte_visual?: string;
  /** El inspector puede marcar "visto, cumple" (reglas visuales o mixtas, nunca documentales). */
  admite_visto_cumple?: boolean;
  measures: NormativeMeasureSpec[];
}

export interface NormativeCheckResult {
  rule_id: string;
  revision: number;
  source_id: string;
  article: string;
  metodo: string;
  requisito: string;
  outcome: NormativeOutcome;
  outcome_label: string;
  motivo: string;
  measures: Array<NormativeMeasureSpec & {
    value: number | null;
    tramo?: NormativeTramo | null;
    ok: boolean | null;
    detail: string;
  }>;
  /** Cumple porque el inspector declaró "visto, cumple" en terreno. */
  visto_cumple?: boolean;
  is_suggestion: boolean;
  is_draft: boolean;
}

/**
 * Lo que el inspector informa por regla: si aplica, sus medidas (texto tal como
 * lo escribió) y el tramo elegido con un toque. Una cifra escrita manda sobre el tramo.
 */
export type NormativeInputs = Record<
  string,
  {
    aplica: boolean;
    valores: Record<string, string>;
    tramos?: Record<string, NormativeTramo>;
    /** "Visto, cumple": verificado a la vista lo que no se mide. */
    visto_cumple?: boolean;
  }
>;

export interface NormativeExamEnvelope {
  label: string;
  notice: string;
  checks_version: string | null;
}

export interface ProtocolsPayload {
  protocol_version: string;
  project_name: string;
  site_assignments: Record<string, SiteAssignment>;
  rooms: Record<string, { room_name: string; steps: StepDef[] }>;
  normative_checks?: Record<string, NormativeCheckDef[]>;
  normative_exam?: NormativeExamEnvelope;
}

export type VisualValidationStatus =
  | "pending_sync"
  | "aligned"
  | "rejected_evidence"
  | "pending_visual_verification";

export interface VisualAlignmentResult {
  aligned: boolean;
  confidence: number;
  detected_subject: string;
  rejection_reason: string | null;
  retry_guidance: string;
  expected_subject?: string;
  guide_id?: string | null;
  verdict?: string;
  visual_validation_status?: VisualValidationStatus;
  message?: string;
}

export interface ControlInstance {
  instance_id: string;
  session_id: string;
  room_code: string;
  room_label?: string | null;
  step_code: string;
  step_order: number;
  title: string;
  capture_mode: string;
  required_evidence: EvidenceKind[];
  specialty: string;
  severity: "CRITICAL" | "HIGH";
  voice_prompt: string;
  tolerance_ref: string;
  remediation_template: string;
  is_applicable: boolean;
  na_reason: string;
  control_state: ControlState;
  provided_evidence: EvidenceKind[];
  evidence_urls: Record<string, string>;
  deferred_reason: string;
  normative_checks?: NormativeCheckResult[];
  acoustic_check?: TapCheck | null;
  visual_validation_status?: VisualValidationStatus;
  requires_recapture?: boolean;
  visual_rejection?: VisualAlignmentResult | null;
}

/** Golpe comparado con la referencia y decisión del inspector (sugerencia, no dictamen). */
export interface TapCheck {
  comparison: "SIMILAR" | "DIFFERENT" | "NO_REFERENCE";
  comparison_text: string;
  inspector_decision: "ACCEPTED" | "REJECTED" | null;
  decision_text: string;
  reference_id?: string | null;
  audio_url?: string;
  recorded_at?: string;
}

export interface SessionMetrics {
  applicable_a: number;
  not_applicable_na: number;
  conformant_c: number;
  observed_o: number;
  evaluated_e: number;
  pending_p: number;
  completeness_pct: number | null;
  completeness_label: string;
  compliance_pct: number | null;
  compliance_label: string;
}

export interface Observation {
  observation_id: string;
  unit_id: string;
  room_code: string;
  room_label?: string | null;
  step_code: string;
  specialty: string;
  subcontractor_id: string;
  recommended_action: string;
  severity: "CRITICAL" | "HIGH";
  status: string;
  review_status: string;
  summary: string;
  inspector_note: string;
  acoustic_classification: string | null;
  local_comparison?: "SIMILAR" | "DIFFERENT" | "NO_REFERENCE" | null;
  reference_id?: string | null;
  tap_decision?: "ACCEPTED" | "REJECTED" | null;
  evidence_before_url: string;
  evidence_after_url: string;
  evidence_pending: boolean;
  session_id?: string | null;
  instance_id?: string | null;
  visual_validation_status?: VisualValidationStatus;
  requires_recapture?: boolean;
  contract_match_verified: boolean;
  contract_code: string;
  clause_ref: string;
  reviewed_by: string | null;
  review_decision_note: string;
  delivery_status: string;
  normative_checks?: NormativeCheckResult[];
  normative_review?: {
    decision: "CONFIRMA" | "DESCARTA";
    actor_id: string;
    rationale: string;
    reviewed_at: string;
  } | null;
  remediation_decision?: RemediationDecision | null;
}

export interface ReportVersion {
  report_id: string;
  session_id: string;
  version_no: number;
  report_state: "PARTIAL" | "COMPLETE";
  site_id?: string;
  unit_id: string;
  room_codes: string[];
  plan?: InspectionPlan | null;
  inspector_id: string;
  protocol_version: string;
  recipient_name: string | null;
  recipient_channel?: string | null;
  recipient_warning: string | null;
  metrics: SessionMetrics;
  omitted_controls: Array<{
    instance_id: string;
    room_code: string;
    room_label?: string | null;
    step_code: string;
    title: string;
    control_state: string;
    missing_evidence?: string[];
    reason: string;
  }>;
  findings: Array<{
    observation_id: string;
    instance_id?: string | null;
    room_code?: string;
    room_label?: string | null;
    step_code: string;
    severity: string;
    review_status: string;
    evidence_pending: boolean;
    inspector_text: string;
    ai_indication: string | null;
    local_comparison?: "SIMILAR" | "DIFFERENT" | "NO_REFERENCE" | null;
    reference_id?: string | null;
    evidence_before_url?: string;
    evidence_after_url?: string;
    contract_verified: boolean;
    contract_code: string | null;
    clause_ref: string | null;
    normative_checks?: NormativeCheckResult[];
    tap_check?: (TapCheck & { instance_id: string }) | null;
  }>;
  scope_limitation_note: string;
  organization?: { engine: "AZURE_FOUNDRY" | "DETERMINISTIC_FALLBACK"; agent_version?: string | null; ordered_observation_ids: string[]; ordered_pending_ids: string[] } | null;
  delivery_status: string;
  created_at: string;
  normative_exam?: Array<{
    instance_id: string;
    room_code: string;
    room_label?: string | null;
    step_code: string;
    title: string;
    control_state: string;
    checks: NormativeCheckResult[];
  }>;
  normative_summary?: Partial<Record<NormativeOutcome, number>>;
  normative_notice?: string | null;
  acoustic_exam?: Array<TapCheck & {
    instance_id: string;
    room_code: string;
    room_label?: string | null;
    step_code: string;
    title: string;
    control_state: string;
  }>;
  acoustic_notice?: string | null;
}

export interface DashboardUnitCard {
  unit_id: string;
  handover_status: "READY_FOR_HANDOVER" | "BLOCKED_FOR_HANDOVER";
  open_observations: number;
  open_critical: number;
  awaiting_validation: number;
  overdue_sla: number;
  completeness_pct: number | null;
  completeness_label: string;
  compliance_pct: number | null;
  compliance_label: string;
  latest_session_id: string | null;
  latest_session_status: string | null;
  latest_inspector_id: string | null;
  latest_updated_at: string | null;
  latest_report_id: string | null;
  latest_report_version: number | null;
  latest_report_state: "PARTIAL" | "COMPLETE" | null;
  blocking_summaries: string[];
  origin: "FIELD_INSPECTION" | "SEED_SYNTHETIC" | "MIXED";
}

export interface DashboardSpecialtyStat {
  specialty: string;
  open_count: number;
  critical_count: number;
  awaiting_validation_count: number;
  overdue_count: number;
  closed_count: number;
}

export interface DashboardPriorityAction extends Observation {
  sla_state: "ON_TRACK" | "DUE_SOON" | "OVERDUE" | "NO_SLA" | "CLOSED";
  elapsed_hours: number;
  remaining_hours: number | null;
  room_name: string;
  step_title: string;
  sla_hours?: number;
  created_at?: string;
}

export interface ManagerDashboardData {
  generated_at: string;
  site_id: string | null;
  site_name: string;
  include_seed: boolean;
  site_assignment: SiteAssignment | null;
  telegram_status: {
    enabled: boolean;
    dry_run: boolean;
    offline_mode: boolean;
    has_credentials: boolean;
    mode_label: string;
  };
  kpis: {
    total_units: number;
    ready_units: number;
    blocked_units: number;
    open_observations: number;
    open_critical: number;
    awaiting_human_validation: number;
    pending_review_only: number;
    reopened_count: number;
    overdue_sla: number;
    due_soon_sla: number;
    closed_verified: number;
    total_sessions: number;
    completed_sessions: number;
    partial_sessions: number;
    total_reports: number;
    reports_sent_telegram: number;
  };
  sla_breakdown: {
    on_track: number;
    due_soon: number;
    overdue: number;
    no_sla: number;
  };
  unit_cards: DashboardUnitCard[];
  by_specialty: DashboardSpecialtyStat[];
  priority_actions: DashboardPriorityAction[];
  recent_reports: ReportVersion[];
  scorecards: Array<Record<string, unknown>>;
  total_suggested_retention_clp: number;
  scope_note: string;
}

export interface SessionSnapshot {
  session: {
    session_id: string;
    site_id: string;
    unit_id: string;
    room_codes: string[];
    plan?: InspectionPlan | null;
    protocol_version: string;
    inspector_id: string;
    status: string;
    updated_at: string;
  };
  site_assignment: SiteAssignment | null;
  recipient_warning: string | null;
  metrics: SessionMetrics;
  next_control: ControlInstance | null;
  omitted_controls: ReportVersion["omitted_controls"];
  controls: ControlInstance[];
  observations: Observation[];
  reports: ReportVersion[];
}

export interface QueuedOperation {
  op_id: string;
  kind: "CREATE_SESSION" | "EVALUATE_CONTROL" | "CREATE_REPORT";
  session_id: string;
  instance_id?: string;
  payload: Record<string, string | boolean | string[] | InspectionPlan>;
  audio_blob?: Blob;
  photo_blob?: Blob;
  extra_photo_blobs?: Blob[];
  captured_at_local: string;
  seq?: number;
  sync_state: SyncState;
  last_error?: string;
  attempts?: number;
  retry_at?: number;
}

// --- Agente de soluciones y planificación (estimados de referencia) ---

export interface RemediationOptionSummary {
  costo_total_clp: number;
  duracion_horas_trabajo: number;
  termino_estimado: string;
  cumple_plazo_contractual: boolean | null;
  holgura_horas: number | null;
}

export interface RemediationOption {
  option_id: string;
  titulo: string;
  descripcion: string;
  cuando_conviene: string;
  riesgos: string[];
  recomendada: boolean;
  justificacion: string;
  resumen: RemediationOptionSummary;
}

export interface RemediationProposal {
  observation_id: string;
  hallazgo_tipo: string;
  fuente: "PLAYBOOK" | "PLANTILLA_GENERICA";
  opciones: RemediationOption[];
  recomendacion_id: string;
  motivo_recomendacion: string;
  plazo_contractual_vence: string | null;
  aviso: string;
  engine: "REMOTE_LLM" | "DETERMINISTIC_FALLBACK";
  contexto_obra?: ContextoObra | null;
}

/** Cruce del hallazgo con el Gantt y el presupuesto de la obra (ficticia, Hack CChC). */
export interface ContextoObra {
  obra: string;
  obra_ficticia: boolean;
  fecha_corte: string;
  spi_corte: number | null;
  unidad: string;
  piso: number;
  actividad: {
    edt: string;
    nombre: string;
    inicio: string;
    fin: string;
    holgura_dh: number;
    ruta_critica: boolean;
    avance_plan_pct: number;
    avance_real_pct: number;
  };
  hito_siguiente: { edt: string; nombre: string; fecha: string } | null;
  partida: { codigo: string; descripcion: string; unidad: string; pu_uf: number; pu_clp: number } | null;
  impacto: string;
  impactos: {
    option_id: string;
    dias_obra: number;
    cabe_en_holgura: boolean | null;
    atraso_potencial_dh: number | null;
    superficie_m2: number | null;
    valor_contrato_superficie_clp: number | null;
    texto: string;
  }[];
  aviso: string;
}

export interface RemediationLine {
  tipo: "HUMANO" | "TECNICO" | "INFRAESTRUCTURA";
  descripcion: string;
  unidad: string;
  cantidad: number;
  precio_unitario_clp: number;
  subtotal_clp: number;
}

export interface RemediationTask {
  tarea_id: string;
  nombre: string;
  recurso: string;
  tipo: "TRABAJO" | "ESPERA";
  horas: number;
  inicio: string;
  termino: string;
  depende_de: string[];
}

export interface RemediationPlan {
  observation_id: string;
  option_id: string;
  titulo: string;
  resumen: string;
  recursos: {
    humanos: RemediationLine[];
    tecnicos: RemediationLine[];
    infraestructura: RemediationLine[];
  };
  presupuesto: {
    moneda: string;
    partidas: RemediationLine[];
    costo_directo_clp: number;
    gastos_generales_pct: number;
    gastos_generales_clp: number;
    contingencia_pct: number;
    contingencia_clp: number;
    total_clp: number;
    cargo_sugerido: string;
  };
  programacion: {
    zona_horaria: string;
    inicio: string;
    termino: string;
    horas_trabajo: number;
    tareas: RemediationTask[];
    plazo_contractual_vence: string | null;
    cumple_plazo_contractual: boolean | null;
    holgura_horas: number | null;
    alerta: string | null;
  };
  contexto_obra?: ContextoObra | null;
  aviso: string;
}

export interface RemediationDecision {
  option_id: string;
  chosen_by: string;
  chosen_role: string;
  chosen_at: string;
  rationale: string;
  engine: "REMOTE_LLM" | "DETERMINISTIC_FALLBACK";
  plan: RemediationPlan;
}
