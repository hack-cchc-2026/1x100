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
  | "RECOVERABLE_ERROR";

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

export interface ProtocolsPayload {
  protocol_version: string;
  project_name: string;
  site_assignments: Record<string, SiteAssignment>;
  rooms: Record<string, { room_name: string; steps: StepDef[] }>;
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
  severity: "CRITICAL" | "HIGH";
  status: string;
  review_status: string;
  summary: string;
  inspector_note: string;
  acoustic_classification: string | null;
  local_comparison?: "SIMILAR" | "DIFFERENT" | "NO_REFERENCE" | null;
  reference_id?: string | null;
  evidence_before_url: string;
  evidence_after_url: string;
  evidence_pending: boolean;
  contract_match_verified: boolean;
  contract_code: string;
  clause_ref: string;
  reviewed_by: string | null;
  review_decision_note: string;
  delivery_status: string;
}

export interface ReportVersion {
  report_id: string;
  session_id: string;
  version_no: number;
  report_state: "PARTIAL" | "COMPLETE";
  unit_id: string;
  room_codes: string[];
  plan?: InspectionPlan | null;
  inspector_id: string;
  protocol_version: string;
  recipient_name: string | null;
  recipient_warning: string | null;
  metrics: SessionMetrics;
  omitted_controls: Array<{
    instance_id: string;
    room_code: string;
    step_code: string;
    title: string;
    control_state: string;
    reason: string;
  }>;
  findings: Array<{
    observation_id: string;
    step_code: string;
    severity: string;
    review_status: string;
    evidence_pending: boolean;
    inspector_text: string;
    ai_indication: string | null;
    contract_verified: boolean;
    contract_code: string | null;
    clause_ref: string | null;
  }>;
  scope_limitation_note: string;
  delivery_status: string;
  created_at: string;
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
  captured_at_local: string;
  sync_state: SyncState;
  last_error?: string;
}

/** Sugerencia del modelo de visión (opcional). Siempre la confirma el inspector. */
export interface VisionHint {
  available: boolean;
  element_label?: string | null;
  state_hint?: string;
  matches_current_step?: boolean;
  candidate_steps?: Array<{ room_code: string; step_code: string; title: string }>;
  note?: string;
}
