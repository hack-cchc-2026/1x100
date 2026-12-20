import { useEffect, useMemo, useState } from "react";
import { groupOpenObservations, ReworkPreview } from "./ReworkPreview";
import {
  BarListInteractive,
  CategoryScaleBar,
  ProgressCircle,
  TrackerStrip,
} from "./DesignPrimitives";
import {
  buildSlaCategorySegments,
  buildSpecialtyBarRows,
  buildUnitTracker,
} from "../lib/analyticsLayout";
import { hitlCloseBlockers } from "../lib/visualGate";
import {
  AlertTriangle,
  BarChart3,
  Building2,
  Camera,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  ExternalLink,
  FileText,
  LayoutDashboard,
  Printer,
  RefreshCw,
  RotateCcw,
  Send,
  ShieldAlert,
} from "lucide-react";
import {
  formatAcousticResult,
  formatCertainty,
  formatClp,
  formatDeliveryStatus,
  formatRecommendation,
  formatReviewStatus,
  formatRoomName,
  formatSeverity,
  formatShortDate,
  formatSlaLabel,
  formatSpecialtyName,
  formatStepTitle,
  isAudioUrl,
  isImageUrl,
} from "../lib/labels";
import { NormativeResults } from "./NormativeCheckPanel";
import type {
  DashboardUnitCard,
  ManagerDashboardData,
  Observation,
  ProtocolsPayload,
  ReportVersion,
  SiteAssignment,
} from "../types";
import { RemediationPanel } from "./RemediationPanel";

type ManagerSubTab = "resumen" | "hallazgos" | "informes" | "desempeno";
type UnitFilter = "ALL" | "BLOCKED" | "AWAITING" | "READY";

interface PendingDecision {
  obs: Observation;
  decision: "APPROVE_CLOSE" | "REOPEN";
}

interface ManagerWorkspaceProps {
  online: boolean;
  protocols: ProtocolsPayload | null;
  assignment: SiteAssignment | null;
  dashboard: ManagerDashboardData | null;
  includeSeed: boolean;
  onToggleIncludeSeed: (next: boolean) => void;
  inboxReports: ReportVersion[];
  inboxPendingObs: Observation[];
  scorecards: Array<Record<string, unknown>>;
  reviewNote: Record<string, string>;
  onReviewNoteChange: (obsId: string, note: string) => void;
  onRefreshInbox: () => void;
  onRefreshScorecards: () => void;
  onSendReportTelegram: (reportId: string) => Promise<void>;
  onAttachClosurePhoto: (
    obsId: string,
    e: React.ChangeEvent<HTMLInputElement>
  ) => void;
  onHumanReview: (
    obsId: string,
    decision: "APPROVE_CLOSE" | "REOPEN",
    rationale: string
  ) => Promise<boolean>;
  onNormativeReview: (
    obsId: string,
    decision: "CONFIRMA" | "DESCARTA",
    rationale: string
  ) => Promise<boolean>;
}

/**
 * Espacio ejecutivo del Encargado de Obra:
 * Tablero de control general, revisión Antes/Después, informes versionados
 * con despacho a Telegram / PDF y desempeño histórico de subcontratistas.
 */
export function ManagerWorkspace({
  online,
  protocols,
  assignment,
  dashboard,
  includeSeed,
  onToggleIncludeSeed,
  inboxReports,
  inboxPendingObs,
  scorecards,
  reviewNote,
  onReviewNoteChange,
  onRefreshInbox,
  onRefreshScorecards,
  onSendReportTelegram,
  onAttachClosurePhoto,
  onHumanReview,
  onNormativeReview,
}: ManagerWorkspaceProps) {
  const [subTab, setSubTab] = useState<ManagerSubTab>("resumen");
  const [unitFilter, setUnitFilter] = useState<UnitFilter>("ALL");
  const [selectedUnitId, setSelectedUnitId] = useState<string | null>(null);
  const [selectedSpecialty, setSelectedSpecialty] = useState<string | null>(null);
  const [expandedReportId, setExpandedReportId] = useState<string | null>(null);
  const [sendingReportId, setSendingReportId] = useState<string | null>(null);
  const [pendingDecision, setPendingDecision] = useState<PendingDecision | null>(
    null
  );
  const [sendingProposal, setSendingProposal] = useState(false);
  const [proposalStatus, setProposalStatus] = useState<Record<string, string>>({});

  async function requestProposal(reportId: string, observationId: string) {
    const key = JSON.stringify([reportId, observationId]);
    function status(message: string) {
      setProposalStatus((old) => ({ ...old, [key]: message }));
    }
    setSendingProposal(true);
    status("Preparando propuesta…");
    try {
      const response = await fetch(
        `/api/v1/reports/${encodeURIComponent(reportId)}/proposals/${encodeURIComponent(observationId)}/send-telegram`,
        { method: "POST" }
      );
      const data = await response.json();
      if (!response.ok) {
        status(typeof data.detail === "string" ? data.detail : "Revisa los permisos de envío.");
      } else if (data.outcome === "PROVIDER_ACCEPTED") {
        status(data.duplicate ? "La propuesta ya fue enviada." : "Propuesta enviada. El hallazgo sigue abierto.");
      } else if (data.outcome === "TIMEOUT_UNCERTAIN") {
        status("Envío sin confirmar. Revisa el chat antes de volver a solicitar.");
      } else {
        status("Falló el envío. Revisa la conexión y la configuración de Telegram.");
      }
    } catch {
      status("Sin confirmación del servidor. Revisa el chat.");
    } finally {
      setSendingProposal(false);
    }
  }

  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!pendingDecision) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPendingDecision(null);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [pendingDecision]);

  const filteredUnits = useMemo(() => {
    const units = dashboard?.unit_cards ?? [];
    if (unitFilter === "BLOCKED") {
      return units.filter((u) => u.handover_status === "BLOCKED_FOR_HANDOVER");
    }
    if (unitFilter === "AWAITING") {
      return units.filter((u) => u.awaiting_validation > 0);
    }
    if (unitFilter === "READY") {
      return units.filter((u) => u.handover_status === "READY_FOR_HANDOVER");
    }
    return units;
  }, [dashboard, unitFilter]);

  const filteredPendingObs = useMemo(() => {
    return inboxPendingObs.filter((o) => {
      if (selectedUnitId && o.unit_id !== selectedUnitId) return false;
      if (selectedSpecialty && o.specialty !== selectedSpecialty) return false;
      return true;
    });
  }, [inboxPendingObs, selectedUnitId, selectedSpecialty]);

  const specialtyRows = useMemo(
    () => buildSpecialtyBarRows(dashboard?.by_specialty ?? [], formatSpecialtyName),
    [dashboard]
  );

  const slaSegments = useMemo(
    () =>
      dashboard
        ? buildSlaCategorySegments(dashboard.sla_breakdown)
        : [],
    [dashboard]
  );

  const unitTrackerItems = useMemo(
    () => buildUnitTracker(dashboard?.unit_cards ?? []),
    [dashboard]
  );

  const slaByObsId = useMemo(() => {
    const map = new Map<
      string,
      { sla_state: string; remaining_hours: number | null }
    >();
    for (const item of dashboard?.priority_actions ?? []) {
      map.set(item.observation_id, {
        sla_state: item.sla_state,
        remaining_hours: item.remaining_hours,
      });
    }
    return map;
  }, [dashboard]);

  const activeScorecards =
    dashboard?.scorecards && dashboard.scorecards.length > 0
      ? dashboard.scorecards
      : scorecards;

  async function confirmHumanDecision() {
    if (!pendingDecision) return;
    setSubmitting(true);
    try {
      const obsId = pendingDecision.obs.observation_id;
      const rationale =
        (reviewNote[obsId] ?? "").trim() ||
        (pendingDecision.decision === "APPROVE_CLOSE"
          ? "Cierre validado visualmente en bandeja."
          : "Reabierto para nueva corrección en terreno.");
      const ok = await onHumanReview(obsId, pendingDecision.decision, rationale);
      if (ok) {
        setPendingDecision(null);
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSendTelegram(reportId: string) {
    setSendingReportId(reportId);
    try {
      await onSendReportTelegram(reportId);
    } finally {
      setSendingReportId(null);
    }
  }

  function openUnitFindings(card: DashboardUnitCard) {
    setSelectedUnitId(card.unit_id);
    setSubTab("hallazgos");
    onRefreshInbox();
  }

  function openUnitReport(card: DashboardUnitCard) {
    if (card.latest_report_id) {
      setExpandedReportId(card.latest_report_id);
    }
    setSelectedUnitId(card.unit_id);
    setSubTab("informes");
    onRefreshInbox();
  }

  const tgEnabled = dashboard?.telegram_status?.enabled ?? false;

  return (
    <div className="role-view">
      {!assignment && (
        <div className="banner warn no-print">
          <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            Falta asignar Encargado de Obra en esta faena. Configura el
            destinatario para recibir alertas e informes automáticos.
          </span>
        </div>
      )}

      {/* Barra de pestañas visible en escritorio para navegación ejecutiva */}
      <div className="desktop-mgr-tabs no-print" role="tablist" aria-label="Vistas del Encargado">
        <button
          type="button"
          role="tab"
          aria-selected={subTab === "resumen"}
          className={`mgr-tab-btn ${subTab === "resumen" ? "active" : ""}`}
          onClick={() => {
            setSubTab("resumen");
            onRefreshInbox();
          }}
        >
          <LayoutDashboard size={16} />
          Resumen Obra
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={subTab === "hallazgos"}
          className={`mgr-tab-btn ${subTab === "hallazgos" ? "active" : ""}`}
          onClick={() => {
            setSubTab("hallazgos");
            onRefreshInbox();
          }}
        >
          <ClipboardCheck size={16} />
          Hallazgos ({inboxPendingObs.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={subTab === "informes"}
          className={`mgr-tab-btn ${subTab === "informes" ? "active" : ""}`}
          onClick={() => {
            setSubTab("informes");
            onRefreshInbox();
          }}
        >
          <FileText size={16} />
          Informes ({inboxReports.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={subTab === "desempeno"}
          className={`mgr-tab-btn ${subTab === "desempeno" ? "active" : ""}`}
          onClick={() => {
            setSubTab("desempeno");
            onRefreshScorecards();
          }}
        >
          <BarChart3 size={16} />
          Contratistas
        </button>
      </div>

      {subTab === "resumen" && (
        <>
          <section className="exec-header-card">
            <div className="exec-header-main">
              <div>
                <div className="exec-kicker">
                  <Building2 size={14} aria-hidden="true" />
                  Control Ejecutivo de Obra
                </div>
                <h1 className="exec-title">
                  {dashboard?.site_name ??
                    assignment?.site_name ??
                    protocols?.project_name ??
                    "Tablero de Terminaciones"}
                </h1>
                <div className="exec-sub">
                  Encargado:{" "}
                  <strong>
                    {assignment?.manager_name ?? "Sin asignar"}
                  </strong>
                  {" · "}
                  <span
                    className={`tg-inline-pill ${tgEnabled ? "live" : "local"}`}
                  >
                    {dashboard?.telegram_status?.mode_label ??
                      "Bandeja interna"}
                  </span>
                </div>
              </div>

              <div className="row-gap no-print">
                <label className="seed-toggle-pill">
                  <input
                    type="checkbox"
                    checked={includeSeed}
                    onChange={(e) => onToggleIncludeSeed(e.target.checked)}
                  />
                  <span>Incluir historial referencial</span>
                </label>
                <button
                  type="button"
                  className="btn btn-compact"
                  onClick={onRefreshInbox}
                  disabled={!online}
                >
                  <RefreshCw size={15} />
                  Actualizar
                </button>
              </div>
            </div>
          </section>

          {/* 4 KPIs minimalistas ejecutivos */}
          <section className="kpi-strip" aria-label="Indicadores principales de obra">
            <article className="kpi-tile kpi-tile-with-ring">
              <div className="kpi-tile-main">
                <div className="kpi-tile-lbl">Unidades aptas</div>
                <div className="kpi-tile-val">
                  {dashboard ? dashboard.kpis.ready_units : 0}
                  <span className="kpi-tile-den">
                    /{dashboard ? dashboard.kpis.total_units : 0}
                  </span>
                </div>
                <div className="kpi-tile-sub">
                  {dashboard?.kpis.blocked_units
                    ? `${dashboard.kpis.blocked_units} bloqueada(s) para entrega`
                    : "Sin unidades bloqueadas"}
                </div>
              </div>
              <ProgressCircle
                value={
                  dashboard && dashboard.kpis.total_units > 0
                    ? (dashboard.kpis.ready_units / dashboard.kpis.total_units) * 100
                    : null
                }
                size={54}
                strokeWidth={5}
                tone={
                  dashboard && dashboard.kpis.blocked_units > 0 ? "warn" : "ok"
                }
                ariaLabel={`Unidades aptas: ${dashboard ? dashboard.kpis.ready_units : 0} de ${dashboard ? dashboard.kpis.total_units : 0}`}
              />
            </article>

            <button
              type="button"
              className="kpi-tile kpi-tile-interactive"
              onClick={() => {
                setSelectedUnitId(null);
                setSelectedSpecialty(null);
                setSubTab("hallazgos");
              }}
            >
              <div className="kpi-tile-lbl">Hallazgos abiertos</div>
              <div className="kpi-tile-val">
                {dashboard?.kpis.open_observations ?? inboxPendingObs.length}
              </div>
              <div className="kpi-tile-sub">
                <span
                  className={
                    (dashboard?.kpis.open_critical ?? 0) > 0
                      ? "text-danger-strong"
                      : ""
                  }
                >
                  {dashboard?.kpis.open_critical ??
                    inboxPendingObs.filter((o) => o.severity === "CRITICAL")
                      .length}{" "}
                  críticos
                </span>{" "}
                · {dashboard?.kpis.closed_verified ?? 0} cerrados
              </div>
            </button>

            <button
              type="button"
              className="kpi-tile kpi-tile-interactive"
              onClick={() => {
                setSelectedUnitId(null);
                setSelectedSpecialty(null);
                setSubTab("hallazgos");
              }}
            >
              <div className="kpi-tile-lbl">Plazos SLA</div>
              <div className="kpi-tile-val">
                {dashboard?.kpis.overdue_sla ?? 0}
              </div>
              <div className="kpi-tile-sub">
                vencidos · {dashboard?.kpis.due_soon_sla ?? 0} por vencer
              </div>
            </button>

            <button
              type="button"
              className="kpi-tile accent kpi-tile-interactive"
              onClick={() => {
                setSelectedUnitId(null);
                setSelectedSpecialty(null);
                setSubTab("hallazgos");
              }}
            >
              <div className="kpi-tile-lbl">Esperando tu firma</div>
              <div className="kpi-tile-val">
                {dashboard?.kpis.awaiting_human_validation ??
                  inboxPendingObs.filter(
                    (o) => o.review_status === "CLOSURE_EVIDENCE_ATTACHED"
                  ).length}
              </div>
              <div className="kpi-tile-sub">
                Antes vs. Después listo para validar
              </div>
            </button>
          </section>

          {/* Analítica minimalista (Especialidades + SLA estilo Tremor) */}
          {dashboard && (
            <div className="analytics-grid">
              <section className="card" aria-label="Hallazgos por especialidad">
                <div className="row-between" style={{ marginBottom: 10 }}>
                  <h2 style={{ margin: 0 }}>Carga por especialidad</h2>
                  <span className="muted-text">Toca para filtrar</span>
                </div>
                {specialtyRows.length === 0 ? (
                  <p className="muted-text" style={{ margin: 0 }}>
                    Sin hallazgos registrados en el alcance actual.
                  </p>
                ) : (
                  <BarListInteractive
                    rows={specialtyRows}
                    activeKey={selectedSpecialty}
                    onSelectRow={(spec) => {
                      setSelectedUnitId(null);
                      setSelectedSpecialty((prev) => (prev === spec ? null : spec));
                      setSubTab("hallazgos");
                      onRefreshInbox();
                    }}
                  />
                )}
              </section>

              <section className="card" aria-label="Salud de plazos y reportes">
                <div className="row-between" style={{ marginBottom: 10 }}>
                  <h2 style={{ margin: 0 }}>Cumplimiento de plazos e informes</h2>
                  <span className="muted-text">
                    {dashboard.kpis.total_reports} informe(s)
                  </span>
                </div>
                {(() => {
                  const s = dashboard.sla_breakdown;
                  return (
                    <>
                      <CategoryScaleBar
                        segments={slaSegments}
                        ariaLabel="Distribución de plazos SLA"
                      />
                      <div className="sla-stats-grid" style={{ marginTop: 12 }}>
                        <div className="sla-stat">
                          <span className="muted-text">En plazo</span>
                          <strong>{s.on_track}</strong>
                        </div>
                        <div className="sla-stat">
                          <span className="muted-text">Por vencer</span>
                          <strong>{s.due_soon}</strong>
                        </div>
                        <div className="sla-stat">
                          <span className="muted-text">Vencidos</span>
                          <strong
                            className={
                              s.overdue > 0 ? "text-danger-strong" : ""
                            }
                          >
                            {s.overdue}
                          </strong>
                        </div>
                        <div className="sla-stat">
                          <span className="muted-text">Enviados Telegram</span>
                          <strong>
                            {dashboard.kpis.reports_sent_telegram}/
                            {dashboard.kpis.total_reports}
                          </strong>
                        </div>
                      </div>
                    </>
                  );
                })()}
                <p className="muted-text" style={{ marginTop: 12, marginBottom: 0, fontSize: "0.84rem" }}>
                  {dashboard.scope_note}
                </p>
              </section>
            </div>
          )}

          {/* Semáforo de unidades */}
          <section className="card" aria-label="Semáforo de entrega por unidad">
            <div className="row-between" style={{ marginBottom: 12 }}>
              <div>
                <h2 style={{ margin: 0 }}>
                  Estado de entrega por unidad ({filteredUnits.length})
                </h2>
                <span className="muted-text">
                  Cada hallazgo crítico abierto bloquea la recepción de la unidad.
                </span>
              </div>
              <div className="chips-wrap" style={{ marginBottom: 0 }}>
                {(
                  [
                    ["ALL", "Todas"],
                    ["BLOCKED", "Bloqueadas"],
                    ["AWAITING", "Por validar"],
                    ["READY", "Sin bloqueos"],
                  ] as const
                ).map(([key, label]) => (
                  <button
                    key={key}
                    type="button"
                    className={`chip-btn ${unitFilter === key ? "active" : ""}`}
                    style={{ minHeight: 38, padding: "0 12px", fontSize: "0.84rem" }}
                    onClick={() => setUnitFilter(key)}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            {unitTrackerItems.length > 0 && (
              <div className="ag-unit-tracker-wrap">
                <div className="ag-unit-tracker-head">
                  <span>Mapa rápido de unidades</span>
                  <span className="muted-text">Toca una unidad para revisar sus hallazgos</span>
                </div>
                <TrackerStrip
                  items={unitTrackerItems}
                  ariaLabel="Mapa rápido de estado por unidad"
                  onSelect={(unit) => {
                    setSelectedSpecialty(null);
                    setSelectedUnitId(unit);
                    setSubTab("hallazgos");
                    onRefreshInbox();
                  }}
                />
              </div>
            )}

            {filteredUnits.length === 0 ? (
              <div className="empty-state" style={{ padding: "20px 12px" }}>
                <p className="muted-text" style={{ margin: 0 }}>
                  No hay unidades registradas en este filtro todavía. Cuando el
                  Inspector inicie o sincronice una visita, aparecerá aquí.
                </p>
              </div>
            ) : (
              <div className="unit-matrix">
                {filteredUnits.map((u) => {
                  const blocked = u.handover_status === "BLOCKED_FOR_HANDOVER";
                  return (
                    <article
                      key={u.unit_id}
                      className={`unit-card ${blocked ? "blocked" : "ready"}`}
                    >
                      <div className="row-between">
                        <strong className="unit-card-id">{u.unit_id}</strong>
                        <span className={`badge ${blocked ? "danger" : "ok"}`}>
                          {blocked ? "Bloqueada" : "Sin bloqueos"}
                        </span>
                      </div>

                      <div className="unit-card-meta">
                        <span>
                          Inspector:{" "}
                          <strong>{u.latest_inspector_id ?? "Referencial"}</strong>
                        </span>
                        {u.origin !== "FIELD_INSPECTION" && (
                          <span className="badge neutral">Referencial</span>
                        )}
                      </div>

                      <div className="unit-card-bars-ring">
                        <ProgressCircle
                          value={u.compliance_pct}
                          size={46}
                          strokeWidth={4}
                          tone={blocked ? "danger" : "ok"}
                          ariaLabel={`Cumplimiento de ${u.unit_id}: ${u.compliance_label}`}
                        />
                        <div className="unit-card-bars">
                          <div>
                            <div className="unit-bar-lbl">
                              <span>Completitud</span>
                              <strong>{u.completeness_label}</strong>
                            </div>
                            <div className="thin-track">
                              <div
                                className="thin-fill dark"
                                style={{ width: `${u.completeness_pct ?? 0}%` }}
                              />
                            </div>
                          </div>
                          <div>
                            <div className="unit-bar-lbl">
                              <span>Cumplimiento</span>
                              <strong>{u.compliance_label}</strong>
                            </div>
                            <div className="thin-track">
                              <div
                                className="thin-fill ok"
                                style={{ width: `${u.compliance_pct ?? 0}%` }}
                              />
                            </div>
                          </div>
                        </div>
                      </div>

                      {u.blocking_summaries.length > 0 && (
                        <div className="unit-blocking-note">
                          Bloquea: {u.blocking_summaries[0]}
                        </div>
                      )}

                      <div className="unit-card-actions">
                        {u.open_observations > 0 && (
                          <button
                            type="button"
                            className="btn btn-compact btn-ghost"
                            onClick={() => openUnitFindings(u)}
                          >
                            Ver {u.open_observations} hallazgo(s)
                          </button>
                        )}
                        {u.latest_report_id && (
                          <button
                            type="button"
                            className="btn btn-compact btn-ghost"
                            onClick={() => openUnitReport(u)}
                          >
                            Informe v{u.latest_report_version}
                          </button>
                        )}
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>

          {/* Cola de acción rápida */}
          {dashboard && dashboard.priority_actions.length > 0 && (
            <section className="card" aria-label="Atención prioritaria">
              <div className="row-between" style={{ marginBottom: 10 }}>
                <h2 style={{ margin: 0 }}>Atención prioritaria hoy</h2>
                <button
                  type="button"
                  className="btn btn-compact btn-ghost"
                  onClick={() => {
                    setSelectedUnitId(null);
                    setSubTab("hallazgos");
                  }}
                >
                  Ir a todos los hallazgos
                </button>
              </div>
              <div className="priority-list">
                {dashboard.priority_actions.slice(0, 5).map((item) => {
                  const sla = formatSlaLabel(
                    item.sla_state,
                    item.remaining_hours
                  );
                  return (
                    <div key={item.observation_id} className="priority-row">
                      <div style={{ minWidth: 0 }}>
                        <div className="priority-title">
                          {item.unit_id} · {item.room_name} · {item.step_title}
                        </div>
                        <div className="muted-text">
                          {item.inspector_note || item.summary}
                        </div>
                        <div className="row-gap" style={{ marginTop: 6 }}>
                          <span
                            className={`badge ${
                              item.severity === "CRITICAL" ? "danger" : "warn"
                            }`}
                          >
                            {formatSeverity(item.severity)}
                          </span>
                          <span className={`badge ${sla.tone}`}>
                            <Clock size={12} />
                            {sla.text}
                          </span>
                          <span
                            className={`badge ${
                              item.review_status === "CLOSURE_EVIDENCE_ATTACHED"
                                ? "info"
                                : "neutral"
                            }`}
                          >
                            {formatReviewStatus(item.review_status)}
                          </span>
                        </div>
                      </div>
                      <button
                        type="button"
                        className="btn btn-compact btn-manager"
                        onClick={() => {
                          setSelectedUnitId(item.unit_id);
                          setSubTab("hallazgos");
                        }}
                      >
                        Revisar
                      </button>
                    </div>
                  );
                })}
              </div>
            </section>
          )}
        </>
      )}

      {subTab === "hallazgos" && (
        <>
          <div className="row-between" style={{ marginBottom: 12 }}>
            <div>
              <h2 style={{ margin: 0, fontSize: "1.2rem" }}>
                Hallazgos por revisar ({filteredPendingObs.length})
              </h2>
              <span className="muted-text">
                Ninguna foto ni análisis IA cierra automáticamente un hallazgo.
              </span>
            </div>
            <div className="row-gap">
              {selectedUnitId && (
                <button
                  type="button"
                  className="btn btn-compact btn-ghost"
                  onClick={() => setSelectedUnitId(null)}
                >
                  Unidad: {selectedUnitId} ×
                </button>
              )}
              {selectedSpecialty && (
                <button
                  type="button"
                  className="btn btn-compact btn-ghost"
                  onClick={() => setSelectedSpecialty(null)}
                >
                  Especialidad: {formatSpecialtyName(selectedSpecialty)} ×
                </button>
              )}
              <button
                type="button"
                className="btn btn-compact"
                onClick={onRefreshInbox}
                disabled={!online}
              >
                <RefreshCw size={15} />
                Actualizar
              </button>
            </div>
          </div>

          <ReworkPreview observations={filteredPendingObs} />

          {filteredPendingObs.length === 0 ? (
            <section className="card">
              <div className="empty-state">
                <span className="empty-state-icon" aria-hidden="true">
                  <CheckCircle2 size={28} color="#15803d" />
                </span>
                <h2>Bandeja al día</h2>
                <p className="muted-text" style={{ margin: 0 }}>
                  No hay hallazgos pendientes de revisión humana
                  {selectedUnitId ? ` en ${selectedUnitId}` : ""}
                  {selectedSpecialty
                    ? ` para ${formatSpecialtyName(selectedSpecialty)}`
                    : ""}
                  {!selectedUnitId && !selectedSpecialty ? " en este momento" : ""}.
                </p>
                <button
                  type="button"
                  className="btn btn-manager"
                  style={{ marginTop: 8 }}
                  onClick={onRefreshInbox}
                  disabled={!online}
                >
                  <RefreshCw size={16} />
                  Actualizar bandeja
                </button>
              </div>
            </section>
          ) : (
            groupOpenObservations(filteredPendingObs).map(
              ([group, observations]) => (
                <section key={group} aria-label={group}>
                  <h3 style={{ margin: "12px 0 8px" }}>
                    {group} ({observations.length})
                  </h3>
                  {observations.map((obs) => {
                    const stepTitle = formatStepTitle(
                      obs.step_code,
                      obs.room_code,
                      protocols
                    );
                    const roomName =
                      obs.room_label || formatRoomName(obs.room_code, protocols);
                    const beforeIsImg = isImageUrl(obs.evidence_before_url);
                    const beforeIsAudio = isAudioUrl(obs.evidence_before_url);
                    const afterIsImg = isImageUrl(obs.evidence_after_url);
                    const slaMeta = slaByObsId.get(obs.observation_id);
                    const slaPill = slaMeta
                      ? formatSlaLabel(slaMeta.sla_state, slaMeta.remaining_hours)
                      : null;

                    return (
                      <article key={obs.observation_id} className="card">
                        <div className="row-between">
                          <div>
                            <strong style={{ fontSize: "1.05rem" }}>
                              {obs.unit_id} · {stepTitle}
                            </strong>
                            <div className="muted-text">{roomName}</div>
                          </div>
                          <div className="row-gap">
                            <span
                              className={`badge ${
                                obs.severity === "CRITICAL" ? "danger" : "warn"
                              }`}
                            >
                              {formatSeverity(obs.severity)}
                            </span>
                            {slaPill && (
                              <span className={`badge ${slaPill.tone}`}>
                                {slaPill.text}
                              </span>
                            )}
                            <span
                              className={`badge ${
                                obs.review_status === "CLOSURE_EVIDENCE_ATTACHED"
                                  ? "info"
                                  : "warn"
                              }`}
                            >
                              {formatReviewStatus(obs.review_status)}
                            </span>
                            {(obs.requires_recapture ||
                              obs.visual_validation_status === "rejected_evidence") && (
                              <span className="badge danger">
                                Requiere recaptura visual
                              </span>
                            )}
                            {obs.visual_validation_status === "pending_visual_verification" && (
                              <span className="badge warn">
                                Verificación visual pendiente
                              </span>
                            )}
                          </div>
                        </div>

                        <p className="obs-note">
                          {obs.inspector_note || obs.summary}
                        </p>

                        {obs.local_comparison && (
                          <div className="muted-text">
                            <strong>Comparación en terreno · Orientativa</strong>{" "}
                            {
                              {
                                SIMILAR: "Sonido similar",
                                DIFFERENT: "Sonido distinto, revisar",
                                NO_REFERENCE: "Audio sin referencia",
                              }[obs.local_comparison]
                            }
                            {obs.reference_id && (
                              <small> · {obs.reference_id}</small>
                            )}
                            {obs.tap_decision && obs.local_comparison !== "NO_REFERENCE" && (
                              <> · {obs.tap_decision === "ACCEPTED" ? "El inspector está de acuerdo" : "El inspector no está de acuerdo"}</>
                            )}
                          </div>
                        )}
                        {obs.acoustic_classification && (
                          <div className="muted-text">
                            <strong>Análisis acústico (referencial):</strong>{" "}
                            {formatAcousticResult(obs.acoustic_classification)}
                          </div>
                        )}

                        {!!obs.normative_checks?.length && (
                          <div className="norm-review">
                            <NormativeResults
                              checks={obs.normative_checks}
                              notice={protocols?.normative_exam?.notice ?? null}
                              title="Examen normativo de referencia (sugerencia)"
                            />
                            {obs.normative_review ? (
                              <p className="muted-text">
                                <strong>
                                  {obs.normative_review.decision === "CONFIRMA"
                                    ? "Sugerencia confirmada"
                                    : "Sugerencia descartada"}
                                </strong>{" "}
                                por {obs.normative_review.actor_id}:{" "}
                                {obs.normative_review.rationale}
                              </p>
                            ) : (
                              <div className="thumb-decisions">
                                <button
                                  type="button"
                                  className="btn btn-compact"
                                  onClick={() =>
                                    onNormativeReview(
                                      obs.observation_id,
                                      "CONFIRMA",
                                      (reviewNote[obs.observation_id] ?? "").trim() ||
                                        "Sugerencia normativa revisada y confirmada."
                                    )
                                  }
                                >
                                  <CheckCircle2 size={16} />
                                  Confirmar sugerencia
                                </button>
                                <button
                                  type="button"
                                  className="btn btn-compact"
                                  onClick={() =>
                                    onNormativeReview(
                                      obs.observation_id,
                                      "DESCARTA",
                                      (reviewNote[obs.observation_id] ?? "").trim() ||
                                        "Sugerencia normativa descartada tras revisión."
                                    )
                                  }
                                >
                                  <RotateCcw size={16} />
                                  Descartar sugerencia
                                </button>
                              </div>
                            )}
                          </div>
                        )}

                        {obs.contract_match_verified && (
                          <div className="contract-box">
                            <strong>Referencia contractual:</strong>{" "}
                            {obs.contract_code} · Cláusula {obs.clause_ref}
                          </div>
                        )}

                        <RemediationPanel
                          observationId={obs.observation_id}
                          online={online}
                          actorName={assignment?.manager_name ?? "Encargado Obra"}
                          existingDecision={obs.remediation_decision}
                        />

                        <div className="compare-grid">
                          <div className="compare-slot">
                            <span className="compare-label">Antes (terreno)</span>
                            <div
                              className={`compare-frame ${beforeIsImg ? "has-media" : ""}`}
                            >
                              {beforeIsImg ? (
                                <img
                                  src={obs.evidence_before_url}
                                  alt={`${roomName}, ${stepTitle}, antes`}
                                />
                              ) : beforeIsAudio ? (
                                <audio
                                  controls
                                  src={obs.evidence_before_url}
                                  style={{ width: "100%" }}
                                />
                              ) : (
                                <span>Foto inicial pendiente</span>
                              )}
                            </div>
                          </div>

                          <div className="compare-slot">
                            <span className="compare-label">
                              Después (reparación)
                            </span>
                            <div
                              className={`compare-frame ${afterIsImg ? "has-media" : ""}`}
                            >
                              {afterIsImg ? (
                                <img
                                  src={obs.evidence_after_url}
                                  alt={`${roomName}, ${stepTitle}, después`}
                                />
                              ) : (
                                <span>Sin foto posterior aún</span>
                              )}
                            </div>
                          </div>
                        </div>

                        <label
                          className="capture-tile compact"
                          htmlFor={`closure-photo-${obs.observation_id}`}
                        >
                          <input
                            id={`closure-photo-${obs.observation_id}`}
                            type="file"
                            accept="image/*"
                            capture="environment"
                            className="sr-only"
                            onChange={(e) =>
                              onAttachClosurePhoto(obs.observation_id, e)
                            }
                          />
                          <span className="capture-tile-icon" aria-hidden="true">
                            <Camera size={18} />
                          </span>
                          <span className="capture-tile-text">
                            <span className="capture-tile-title">
                              {afterIsImg
                                ? "Reemplazar foto posterior"
                                : "Subir foto posterior de reparación"}
                            </span>
                            <span className="capture-tile-sub">
                              Adjuntar foto no cierra el hallazgo automáticamente.
                            </span>
                          </span>
                        </label>

                        <div className="thumb-decisions">
                          <button
                            type="button"
                            className="btn btn-ok"
                            onClick={() =>
                              setPendingDecision({
                                obs,
                                decision: "APPROVE_CLOSE",
                              })
                            }
                          >
                            <CheckCircle2 size={18} />
                            Validar y cerrar
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger"
                            onClick={() =>
                              setPendingDecision({ obs, decision: "REOPEN" })
                            }
                          >
                            <RotateCcw size={18} />
                            Reabrir
                          </button>
                        </div>
                      </article>
                    );
                  })}
                </section>
              )
            )
          )}
        </>
      )}

      {subTab === "informes" && (
        <>
          <div className="row-between no-print" style={{ marginBottom: 12 }}>
            <div>
              <h2 style={{ margin: 0, fontSize: "1.2rem" }}>
                Informes ejecutivos versionados ({inboxReports.length})
              </h2>
              <span className="muted-text">
                Cada informe incluye trazabilidad del inspector, hallazgos,
                omisiones y envío directo a Telegram o PDF.
              </span>
            </div>
            <div className="row-gap">
              {selectedUnitId && (
                <button
                  type="button"
                  className="btn btn-compact btn-ghost"
                  onClick={() => setSelectedUnitId(null)}
                >
                  Unidad: {selectedUnitId} ×
                </button>
              )}
              <button
                type="button"
                className="btn btn-compact"
                onClick={onRefreshInbox}
                disabled={!online}
              >
                <RefreshCw size={15} />
                Actualizar
              </button>
            </div>
          </div>

          {inboxReports.length === 0 ? (
            <section className="card">
              <div className="empty-state">
                <span className="empty-state-icon" aria-hidden="true">
                  <FileText size={26} />
                </span>
                <h2>Aún no hay informes</h2>
                <p className="muted-text" style={{ margin: 0 }}>
                  Cuando el Inspector sincronice una visita, aparecerá aquí con
                  sus métricas congeladas, hallazgos y envío automático.
                </p>
              </div>
            </section>
          ) : (
            inboxReports
              .filter((r) => !selectedUnitId || r.unit_id === selectedUnitId)
              .map((rep, idx) => {
                const isExpanded =
                  expandedReportId === rep.report_id ||
                  (expandedReportId === null && idx === 0);
                const deliveryBadgeClass =
                  rep.delivery_status === "ALERT_SENT"
                    ? "ok"
                    : rep.delivery_status === "DELIVERY_FAILED"
                      ? "danger"
                      : "info";

                return (
                  <article key={rep.report_id} className="card report-dossier">
                    <div className="row-between">
                      <div>
                        <strong style={{ fontSize: "1.12rem" }}>
                          {rep.unit_id} · Versión {rep.version_no}
                        </strong>
                        <div className="muted-text">
                          {formatShortDate(rep.created_at)} · Inspector:{" "}
                          <strong>{rep.inspector_id}</strong>
                          {rep.recipient_name && (
                            <> · Encargado: {rep.recipient_name}</>
                          )}
                        </div>
                      </div>
                      <div className="row-gap">
                        <span
                          className={`badge ${
                            rep.report_state === "COMPLETE" ? "ok" : "warn"
                          }`}
                        >
                          {rep.report_state === "COMPLETE"
                            ? "Informe completo"
                            : "Informe parcial"}
                        </span>
                        <span className={`badge ${deliveryBadgeClass}`}>
                          {formatDeliveryStatus(rep.delivery_status)}
                        </span>
                      </div>
                    </div>

                    {rep.organization && (
                      <div className="muted-text" style={{ marginTop: 8 }}>
                        Orden de prioridades: {rep.organization.agent_version ?? "motor determinista local"}.
                      </div>
                    )}
                    <div className="metrics-grid" style={{ marginTop: 12 }}>
                      <div className="metric-box">
                        <div className="metric-val">
                          {rep.metrics.completeness_label}
                        </div>
                        <div className="metric-lbl">
                          Completitud ({rep.metrics.evaluated_e}/
                          {rep.metrics.applicable_a})
                        </div>
                        <div className="thin-track" style={{ marginTop: 8 }}>
                          <div
                            className="thin-fill dark"
                            style={{
                              width: `${rep.metrics.completeness_pct ?? 0}%`,
                            }}
                          />
                        </div>
                      </div>
                      <div className="metric-box">
                        <div className="metric-val">
                          {rep.metrics.compliance_label}
                        </div>
                        <div className="metric-lbl">
                          Cumplimiento ({rep.metrics.conformant_c}/
                          {rep.metrics.evaluated_e})
                        </div>
                        <div className="thin-track" style={{ marginTop: 8 }}>
                          <div
                            className="thin-fill ok"
                            style={{
                              width: `${rep.metrics.compliance_pct ?? 0}%`,
                            }}
                          />
                        </div>
                      </div>
                      <div className="metric-box">
                        <div className="metric-val">
                          {rep.metrics.observed_o} obs. / {rep.metrics.pending_p}{" "}
                          pend.
                        </div>
                        <div className="metric-lbl">
                          {rep.metrics.not_applicable_na} no aplica · Protocolo v
                          {rep.protocol_version}
                        </div>
                      </div>
                    </div>

                    {/* Barra de acciones ejecutivas del informe */}
                    <div className="report-toolbar no-print">
                      <button
                        type="button"
                        className="btn btn-compact btn-primary"
                        disabled={!online || sendingReportId === rep.report_id}
                        onClick={() => void handleSendTelegram(rep.report_id)}
                      >
                        <Send size={15} />
                        {sendingReportId === rep.report_id
                          ? "Enviando a Telegram…"
                          : "Enviar por Telegram"}
                      </button>

                      <a
                        className="btn btn-compact"
                        href={`/api/v1/reports/${encodeURIComponent(rep.report_id)}/export`}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <ExternalLink size={15} />
                        Abrir informe HTML
                      </a>

                      <button
                        type="button"
                        className="btn btn-compact"
                        onClick={() => {
                          setExpandedReportId(rep.report_id);
                          window.setTimeout(() => window.print(), 80);
                        }}
                      >
                        <Printer size={15} />
                        Imprimir / PDF
                      </button>

                      <button
                        type="button"
                        className="btn btn-compact btn-ghost"
                        onClick={() =>
                          setExpandedReportId(
                            isExpanded ? "__none__" : rep.report_id
                          )
                        }
                      >
                        {isExpanded ? "Ocultar detalle" : "Ver detalle completo"}
                      </button>
                    </div>

                    {isExpanded && (
                      <div className="report-detail-body">
                        <div className="report-section-block">
                          <h3>
                            Hallazgos del informe ({rep.findings.length})
                          </h3>
                          {rep.findings.length === 0 ? (
                            <p className="muted-text" style={{ margin: 0 }}>
                              Sin hallazgos registrados en los controles
                              evaluados de esta visita.
                            </p>
                          ) : (
                            <div className="report-findings-list">
                              {rep.findings.map((f) => {
                                const rName =
                                  f.room_label ||
                                  (f.room_code
                                    ? formatRoomName(f.room_code, protocols)
                                    : "Recinto");
                                const sTitle = formatStepTitle(
                                  f.step_code,
                                  f.room_code,
                                  protocols
                                );
                                return (
                                  <div
                                    key={f.observation_id}
                                    className="report-finding-item"
                                  >
                                    <div className="row-between">
                                      <strong>
                                        {rName} · {sTitle}
                                      </strong>
                                      <div className="row-gap">
                                        <span
                                          className={`badge ${
                                            f.severity === "CRITICAL"
                                              ? "danger"
                                              : "warn"
                                          }`}
                                        >
                                          {formatSeverity(f.severity)}
                                        </span>
                                        <span className="badge neutral">
                                          {formatReviewStatus(f.review_status)}
                                        </span>
                                      </div>
                                    </div>
                                    <p style={{ margin: "6px 0" }}>
                                      {f.inspector_text}
                                    </p>
                                    {f.review_status !== "CLOSED_BY_HUMAN" && (
                                      <div>
                                        <button
                                          type="button"
                                          className="btn btn-compact"
                                          disabled={sendingProposal || !tgEnabled || rep.delivery_status !== "ALERT_SENT"}
                                          aria-label={`Pedir resolución por Telegram para ${rName}, ${sTitle}`}
                                          onClick={() => void requestProposal(rep.report_id, f.observation_id)}
                                        >
                                          Pedir resolución por Telegram
                                        </button>
                                        <p role="status" className="muted-text">
                                          {proposalStatus[JSON.stringify([rep.report_id, f.observation_id])] ||
                                            (!tgEnabled ? "Telegram deshabilitado." :
                                              rep.delivery_status !== "ALERT_SENT" ? "Envía primero el informe." :
                                                "Envía alternativas al encargado sin aprobar trabajos.")}
                                        </p>
                                      </div>
                                    )}
                                    {f.contract_verified && f.contract_code && (
                                      <div className="muted-text">
                                        Contrato {f.contract_code} ·{" "}
                                        {f.clause_ref}
                                      </div>
                                    )}
                                    {(isImageUrl(f.evidence_before_url) ||
                                      isImageUrl(f.evidence_after_url)) && (
                                      <div className="report-thumbs">
                                        {isImageUrl(f.evidence_before_url) && (
                                          <img
                                            src={f.evidence_before_url}
                                            alt={`${rName}, ${sTitle}, antes`}
                                          />
                                        )}
                                        {isImageUrl(f.evidence_after_url) && (
                                          <img
                                            src={f.evidence_after_url}
                                            alt={`${rName}, ${sTitle}, después`}
                                          />
                                        )}
                                      </div>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          )}
                        </div>

                        {rep.omitted_controls.length > 0 && (
                          <div className="report-section-block">
                            <h3>
                              Controles pendientes o postergados (
                              {rep.omitted_controls.length})
                            </h3>
                            <ul className="report-omitted-list">
                              {rep.omitted_controls.map((om) => (
                                <li key={om.instance_id}>
                                  <strong>{om.title}</strong> ({om.room_label || formatRoomName(om.room_code, protocols)}):{" "}
                                  {om.reason}
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {!!rep.acoustic_exam?.length && (
                          <details style={{ marginTop: 12 }}>
                            <summary>
                              Prueba de golpe en cerámicas ·{" "}
                              {rep.acoustic_exam.filter((t) => t.comparison === "DIFFERENT").length} suena distinto ·{" "}
                              {rep.acoustic_exam.filter((t) => t.comparison === "SIMILAR").length} suena similar
                            </summary>
                            {rep.acoustic_notice && (
                              <p className="norm-notice">{rep.acoustic_notice}</p>
                            )}
                            <ul className="tap-report-list">
                              {rep.acoustic_exam.map((item) => (
                                <li key={item.instance_id}>
                                  <strong>{item.room_label || formatRoomName(item.room_code, protocols)} · {item.title}</strong>
                                  <br />
                                  {item.comparison_text}
                                  {item.decision_text && <> {item.decision_text}</>}
                                </li>
                              ))}
                            </ul>
                          </details>
                        )}

                        {!!rep.normative_exam?.length && (
                          <details style={{ marginTop: 12 }}>
                            <summary>
                              Examen normativo de referencia ·{" "}
                              {rep.normative_summary?.NO_CUMPLE ?? 0} no cumple ·{" "}
                              {rep.normative_summary?.REQUIERE_REVISION ?? 0} requiere revisión ·{" "}
                              {rep.normative_summary?.CUMPLE ?? 0} cumple
                            </summary>
                            {rep.normative_notice && (
                              <p className="norm-notice">{rep.normative_notice}</p>
                            )}
                            {rep.normative_exam.map((item) => (
                              <NormativeResults
                                key={item.instance_id}
                                checks={item.checks}
                                title={`${item.room_label || formatRoomName(item.room_code, protocols)} · ${item.title}`}
                              />
                            ))}
                          </details>
                        )}

                        {rep.plan && (
                          <details
                            style={{ marginTop: 12, overflowWrap: "anywhere" }}
                          >
                            <summary>
                              Plano {rep.plan.filename} · Rev.{" "}
                              {rep.plan.revision}
                            </summary>
                            <ol>
                              {rep.plan.rooms.map((room, i) => (
                                <li key={i}>
                                  {room.label} · Pág. {room.page} ·{" "}
                                  {formatRoomName(room.room_code, protocols)}
                                </li>
                              ))}
                            </ol>
                            <small>SHA-256 · {rep.plan.sha256}</small>
                          </details>
                        )}

                        <div className="scope-note-box">
                          <strong>Alcance del informe:</strong>{" "}
                          {rep.scope_limitation_note}
                        </div>
                      </div>
                    )}

                    {rep.recipient_warning && (
                      <div className="banner warn" style={{ marginTop: 10 }}>
                        {rep.recipient_warning}
                      </div>
                    )}
                  </article>
                );
              })
          )}
        </>
      )}

      {subTab === "desempeno" && (
        <>
          <div className="banner info">
            <BarChart3 size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>
              <strong>Módulo contractual y retenciones técnicas.</strong>{" "}
              Indicadores auditables (FTR, SLA, reincidencia y certeza N).
              Separados de la retención laboral F30-1 (Ley 20.123) y nunca
              aplican vetos ni descuentos automáticos sin firma humana.
            </span>
          </div>

          <div className="row-between" style={{ marginBottom: 12 }}>
            <div>
              <h2 style={{ margin: 0, fontSize: "1.2rem" }}>
                Desempeño histórico de contratistas
              </h2>
              {dashboard && (
                <span className="muted-text">
                  Retención técnica sugerida total:{" "}
                  <strong>
                    {formatClp(dashboard.total_suggested_retention_clp)}
                  </strong>
                </span>
              )}
            </div>
            <div className="row-gap">
              <label className="seed-toggle-pill">
                <input
                  type="checkbox"
                  checked={includeSeed}
                  onChange={(e) => onToggleIncludeSeed(e.target.checked)}
                />
                <span>Incluir historial referencial</span>
              </label>
              <button
                type="button"
                className="btn btn-compact"
                onClick={onRefreshScorecards}
                disabled={!online}
              >
                <RefreshCw size={15} />
                Actualizar
              </button>
            </div>
          </div>

          {activeScorecards.length === 0 ? (
            <section className="card">
              <p className="muted-text" style={{ margin: 0 }}>
                Sin antecedentes suficientes para mostrar desempeño.
              </p>
            </section>
          ) : (
            activeScorecards.map((sc) => {
              const ftr = Math.round(Number(sc.first_time_right_rate ?? 0) * 100);
              const sla = Math.round(Number(sc.sla_compliance_rate ?? 0) * 100);
              const rec = Math.round(Number(sc.recurrence_rate ?? 0) * 100);
              const retClp = Number(sc.suggested_retention_clp ?? 0);
              const recKey = String(sc.recommendation ?? "");
              const recTone =
                recKey === "RECONTRATAR" || recKey === "REHIRE"
                  ? "ok"
                  : recKey === "NO_RECONTRATAR"
                    ? "danger"
                    : "warn";

              return (
                <article key={String(sc.subcontractor_id)} className="card">
                  <div className="row-between">
                    <div>
                      <strong style={{ fontSize: "1.08rem" }}>
                        {String(sc.company_name)}
                      </strong>
                      <div className="muted-text">
                        Contrato {String(sc.contract_code)} ·{" "}
                        {String(sc.clause_ref)}
                      </div>
                    </div>
                    <div className="row-gap">
                      <ProgressCircle
                        value={Number(sc.score ?? 0)}
                        size={46}
                        strokeWidth={4}
                        tone={recTone}
                        label={`${String(sc.score)}`}
                        ariaLabel={`Puntaje subcontratista: ${String(sc.score)} de 100`}
                      />
                      <span className={`badge ${recTone}`}>
                        {formatRecommendation(recKey)}
                      </span>
                    </div>
                  </div>

                  <div className="scorecard-metrics-grid">
                    <div className="metric-box">
                      <div className="metric-val">{ftr}%</div>
                      <div className="metric-lbl">Aprobado 1ª vez (FTR)</div>
                    </div>
                    <div className="metric-box">
                      <div className="metric-val">{sla}%</div>
                      <div className="metric-lbl">Cumplimiento SLA</div>
                    </div>
                    <div className="metric-box">
                      <div className="metric-val">{rec}%</div>
                      <div className="metric-lbl">Reincidencia</div>
                    </div>
                    <div className="metric-box">
                      <div className="metric-val">
                        N={String(sc.sample_size_n)}
                      </div>
                      <div className="metric-lbl">
                        Certeza {formatCertainty(String(sc.certainty_level))}
                      </div>
                    </div>
                  </div>

                  <div className="row-between" style={{ marginTop: 10 }}>
                    <span className="muted-text">
                      Abiertas: <strong>{String(sc.open_observations ?? 0)}</strong>{" "}
                      ({String(sc.open_critical_observations ?? 0)} críticas)
                    </span>
                    <span className="muted-text">
                      Retención sugerida:{" "}
                      <strong>
                        {retClp > 0
                          ? `${formatClp(retClp)} (${String(sc.retention_pct ?? 0)}%)`
                          : "Sin retención"}
                      </strong>
                    </span>
                  </div>

                  {typeof sc.rationale === "string" && sc.rationale && (
                    <p
                      className="muted-text"
                      style={{ margin: "8px 0 0", fontSize: "0.86rem" }}
                    >
                      {sc.rationale}
                    </p>
                  )}
                </article>
              );
            })
          )}
        </>
      )}

      {pendingDecision && (() => {
        const modalCloseBlockers =
          pendingDecision.decision === "APPROVE_CLOSE"
            ? hitlCloseBlockers(pendingDecision.obs)
            : [];
        return (
        <div
          className="modal-backdrop no-print"
          role="dialog"
          aria-modal="true"
          aria-labelledby="modal-review-title"
          onClick={(e) => {
            if (e.target === e.currentTarget && !submitting) {
              setPendingDecision(null);
            }
          }}
        >
          <div className="modal-card">
            <h2 id="modal-review-title" style={{ margin: "0 0 6px" }}>
              {pendingDecision.decision === "APPROVE_CLOSE"
                ? "Confirmar cierre verificado"
                : "Confirmar reapertura de hallazgo"}
            </h2>
            <p className="muted-text" style={{ margin: "0 0 10px" }}>
              {pendingDecision.obs.unit_id} ·{" "}
              {formatStepTitle(
                pendingDecision.obs.step_code,
                pendingDecision.obs.room_code,
                protocols
              )}
            </p>

            {modalCloseBlockers.length > 0 && (
              <div className="banner danger" role="alert">
                <AlertTriangle
                  size={18}
                  style={{ flexShrink: 0, marginTop: 2 }}
                />
                <span>
                  Cierre HITL bloqueado: {modalCloseBlockers.join(" ")}
                </span>
              </div>
            )}

            <div className="field">
              <label htmlFor="modal-review-note">
                Fundamento de tu decisión humana
              </label>
              <textarea
                id="modal-review-note"
                rows={3}
                value={reviewNote[pendingDecision.obs.observation_id] ?? ""}
                onChange={(e) =>
                  onReviewNoteChange(
                    pendingDecision.obs.observation_id,
                    e.target.value
                  )
                }
                placeholder="Ej. Se verifica reemplazo de palmeta y fragua pareja..."
              />
            </div>

            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-ghost"
                disabled={submitting}
                onClick={() => setPendingDecision(null)}
              >
                Cancelar
              </button>
              <button
                type="button"
                className={`btn ${
                  pendingDecision.decision === "APPROVE_CLOSE"
                    ? "btn-ok"
                    : "btn-danger"
                }`}
                disabled={submitting || modalCloseBlockers.length > 0}
                onClick={confirmHumanDecision}
              >
                {pendingDecision.decision === "APPROVE_CLOSE"
                  ? "Confirmar cierre"
                  : "Confirmar reapertura"}
              </button>
            </div>
          </div>
        </div>
        );
      })()}

      <nav className="bottom-nav no-print" aria-label="Navegación Encargado de Obra">
        <div className="bottom-nav-inner">
          <button
            type="button"
            className={`nav-item ${subTab === "resumen" ? "active" : ""}`}
            onClick={() => {
              setSubTab("resumen");
              onRefreshInbox();
            }}
          >
            <LayoutDashboard size={20} />
            <span>Resumen</span>
          </button>
          <button
            type="button"
            className={`nav-item ${subTab === "hallazgos" ? "active" : ""}`}
            onClick={() => {
              setSubTab("hallazgos");
              onRefreshInbox();
            }}
          >
            <ClipboardCheck size={20} />
            <span>Hallazgos</span>
            {inboxPendingObs.length > 0 && (
              <span className="nav-badge">{inboxPendingObs.length}</span>
            )}
          </button>
          <button
            type="button"
            className={`nav-item ${subTab === "informes" ? "active" : ""}`}
            onClick={() => {
              setSubTab("informes");
              onRefreshInbox();
            }}
          >
            <FileText size={20} />
            <span>Informes</span>
          </button>
          <button
            type="button"
            className={`nav-item ${subTab === "desempeno" ? "active" : ""}`}
            onClick={() => {
              setSubTab("desempeno");
              onRefreshScorecards();
            }}
          >
            <BarChart3 size={20} />
            <span>Contratistas</span>
          </button>
        </div>
      </nav>
    </div>
  );
}
