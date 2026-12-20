import { useEffect, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  Camera,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
} from "lucide-react";
import {
  formatAcousticResult,
  formatCertainty,
  formatDeliveryStatus,
  formatRecommendation,
  formatReviewStatus,
  formatRoomName,
  formatSeverity,
  formatShortDate,
  formatStepTitle,
  isAudioUrl,
  isImageUrl,
} from "../lib/labels";
import { NormativeResults } from "./NormativeCheckPanel";
import type {
  Observation,
  ProtocolsPayload,
  ReportVersion,
  SiteAssignment,
} from "../types";
import { RemediationPanel } from "./RemediationPanel";

type ManagerSubTab = "hallazgos" | "informes" | "desempeno";

interface PendingDecision {
  obs: Observation;
  decision: "APPROVE_CLOSE" | "REOPEN";
}

interface ManagerWorkspaceProps {
  online: boolean;
  protocols: ProtocolsPayload | null;
  assignment: SiteAssignment | null;
  inboxReports: ReportVersion[];
  inboxPendingObs: Observation[];
  scorecards: Array<Record<string, unknown>>;
  reviewNote: Record<string, string>;
  onReviewNoteChange: (obsId: string, note: string) => void;
  onRefreshInbox: () => void;
  onRefreshScorecards: () => void;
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
 * Espacio exclusivo del Encargado de Obra (usuario a cargo del agente):
 * revisión humana de hallazgos Antes/Después, informes versionados e histórico.
 */
export function ManagerWorkspace({
  online,
  protocols,
  assignment,
  inboxReports,
  inboxPendingObs,
  scorecards,
  reviewNote,
  onReviewNoteChange,
  onRefreshInbox,
  onRefreshScorecards,
  onAttachClosurePhoto,
  onHumanReview,
  onNormativeReview,
}: ManagerWorkspaceProps) {
  const [subTab, setSubTab] = useState<ManagerSubTab>("hallazgos");
  const [pendingDecision, setPendingDecision] = useState<PendingDecision | null>(
    null
  );
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!pendingDecision) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setPendingDecision(null);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [pendingDecision]);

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

  return (
    <div className="role-view">
      {!assignment && (
        <div className="banner warn">
          <ShieldAlert size={18} style={{ flexShrink: 0, marginTop: 2 }} />
          <span>
            Falta asignar Encargado de Obra en esta faena. Configura el
            destinatario para recibir alertas automáticas.
          </span>
        </div>
      )}

      {subTab === "hallazgos" && (
        <>
          <div className="row-between" style={{ marginBottom: 12 }}>
            <div>
              <h2 style={{ margin: 0, fontSize: "1.2rem" }}>
                Hallazgos por revisar ({inboxPendingObs.length})
              </h2>
              <span className="muted-text">
                Ninguna foto ni análisis IA cierra automáticamente un hallazgo.
              </span>
            </div>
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

          {inboxPendingObs.length === 0 ? (
            <section className="card">
              <div className="empty-state">
                <span className="empty-state-icon" aria-hidden="true">
                  <CheckCircle2 size={28} color="#15803d" />
                </span>
                <h2>Bandeja al día</h2>
                <p className="muted-text" style={{ margin: 0 }}>
                  No hay hallazgos pendientes de revisión humana en este momento.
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
            inboxPendingObs.map((obs) => {
              const stepTitle = formatStepTitle(
                obs.step_code,
                obs.room_code,
                protocols
              );
              const roomName = obs.room_label || formatRoomName(obs.room_code, protocols);
              const beforeIsImg = isImageUrl(obs.evidence_before_url);
              const beforeIsAudio = isAudioUrl(obs.evidence_before_url);
              const afterIsImg = isImageUrl(obs.evidence_after_url);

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
                      <span
                        className={`badge ${
                          obs.review_status === "CLOSURE_EVIDENCE_ATTACHED"
                            ? "info"
                            : "warn"
                        }`}
                      >
                        {formatReviewStatus(obs.review_status)}
                      </span>
                    </div>
                  </div>

                  <p className="obs-note">
                    {obs.inspector_note || obs.summary}
                  </p>

                  {obs.local_comparison && (
                    <div className="muted-text">
                      <strong>Comparación en terreno · Orientativa</strong>{" "}
                      {{SIMILAR: "Sonido similar", DIFFERENT: "Sonido distinto, revisar",
                        NO_REFERENCE: "Audio sin referencia"}[obs.local_comparison]}
                      {obs.reference_id && <small> · {obs.reference_id}</small>}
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
                          por {obs.normative_review.actor_id}: {obs.normative_review.rationale}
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
                      <strong>Referencia contractual (propuesta P1):</strong>{" "}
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
                      <span className="compare-label">Después (reparación)</span>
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
                        setPendingDecision({ obs, decision: "APPROVE_CLOSE" })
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
            })
          )}
        </>
      )}

      {subTab === "informes" && (
        <>
          <div className="row-between" style={{ marginBottom: 12 }}>
            <h2 style={{ margin: 0, fontSize: "1.2rem" }}>
              Informes versionados ({inboxReports.length})
            </h2>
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

          {inboxReports.length === 0 ? (
            <section className="card">
              <div className="empty-state">
                <span className="empty-state-icon" aria-hidden="true">
                  <FileText size={26} />
                </span>
                <h2>Aún no hay informes</h2>
                <p className="muted-text" style={{ margin: 0 }}>
                  Cuando el Inspector sincronice una visita, aparecerá aquí con
                  sus métricas congeladas.
                </p>
              </div>
            </section>
          ) : (
            inboxReports.map((rep) => (
              <article key={rep.report_id} className="card">
                <div className="row-between">
                  <div>
                    <strong style={{ fontSize: "1.05rem" }}>
                      {rep.unit_id} · Versión {rep.version_no}
                    </strong>
                    <div className="muted-text">
                      {formatShortDate(rep.created_at)} · Inspector:{" "}
                      {rep.inspector_id}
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
                    <span className="badge info">
                      {formatDeliveryStatus(rep.delivery_status)}
                    </span>
                  </div>
                </div>

                <div className="metrics-grid" style={{ marginTop: 12 }}>
                  <div className="metric-box">
                    <div className="metric-val">
                      {rep.metrics.completeness_label}
                    </div>
                    <div className="metric-lbl">
                      Completitud ({rep.metrics.evaluated_e}/
                      {rep.metrics.applicable_a})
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
                  </div>
                  <div className="metric-box">
                    <div className="metric-val">{rep.metrics.pending_p}</div>
                    <div className="metric-lbl">Pendientes al emitir</div>
                  </div>
                </div>

                {!!rep.normative_exam?.length && (
                  <details style={{ marginTop: 16 }}>
                    <summary>
                      Examen normativo de referencia ·{" "}
                      {rep.normative_summary?.NO_CUMPLE ?? 0} no cumple ·{" "}
                      {rep.normative_summary?.REQUIERE_REVISION ?? 0} requiere revisión ·{" "}
                      {rep.normative_summary?.CUMPLE ?? 0} cumple
                    </summary>
                    {rep.normative_notice && <p className="norm-notice">{rep.normative_notice}</p>}
                    {rep.normative_exam.map((item) => (
                      <NormativeResults
                        key={item.instance_id}
                        checks={item.checks}
                        title={`${item.room_label || formatRoomName(item.room_code, protocols)} · ${item.title}`}
                      />
                    ))}
                  </details>
                )}

                {!!rep.acoustic_exam?.length && (
                  <details style={{ marginTop: 16 }}>
                    <summary>
                      Prueba de golpe en cerámicas ·{" "}
                      {rep.acoustic_exam.filter((t) => t.comparison === "DIFFERENT").length} suena distinto ·{" "}
                      {rep.acoustic_exam.filter((t) => t.comparison === "SIMILAR").length} suena similar
                    </summary>
                    {rep.acoustic_notice && <p className="norm-notice">{rep.acoustic_notice}</p>}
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

                {rep.plan && <details style={{marginTop:16,overflowWrap:"anywhere"}}>
                  <summary>Plano {rep.plan.filename} · Rev. {rep.plan.revision}</summary>
                  <ol>{rep.plan.rooms.map((room,i) => <li key={i}>
                    {room.label} · Pág. {room.page} · {formatRoomName(room.room_code, protocols)}
                  </li>)}</ol>
                  <small>SHA-256 · {rep.plan.sha256}</small>
                </details>}
                {rep.recipient_warning && (
                  <div className="banner warn" style={{ marginTop: 10 }}>
                    {rep.recipient_warning}
                  </div>
                )}
              </article>
            ))
          )}
        </>
      )}

      {subTab === "desempeno" && (
        <>
          <div className="banner info">
            <BarChart3 size={18} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>
              <strong>Módulo complementario (fuera del recorrido P0).</strong>{" "}
              Indicadores referenciales de historial: no automatizan pagos,
              retenciones ni vetos.
            </span>
          </div>

          <div className="row-between" style={{ marginBottom: 12 }}>
            <h2 style={{ margin: 0, fontSize: "1.2rem" }}>
              Desempeño histórico de contratistas
            </h2>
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

          {scorecards.length === 0 ? (
            <section className="card">
              <p className="muted-text" style={{ margin: 0 }}>
                Sin antecedentes suficientes para mostrar desempeño.
              </p>
            </section>
          ) : (
            scorecards.map((sc) => (
              <article key={String(sc.subcontractor_id)} className="card">
                <div className="row-between">
                  <strong style={{ fontSize: "1.05rem" }}>
                    {String(sc.company_name)}
                  </strong>
                  <span className="badge info">
                    Puntaje: {String(sc.score)}/100
                  </span>
                </div>
                <div className="row-gap" style={{ marginTop: 8 }}>
                  <span className="badge neutral">
                    Muestra: {String(sc.sample_size_n)}
                  </span>
                  <span className="badge neutral">
                    Certeza: {formatCertainty(String(sc.certainty_level))}
                  </span>
                  <span className="badge neutral">
                    {formatRecommendation(String(sc.recommendation))}
                  </span>
                </div>
              </article>
            ))
          )}
        </>
      )}

      {pendingDecision && (
        <div
          className="modal-backdrop"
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

            {pendingDecision.decision === "APPROVE_CLOSE" &&
              !isImageUrl(pendingDecision.obs.evidence_after_url) && (
                <div className="banner warn">
                  <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
                  <span>
                    Este hallazgo aún no tiene foto posterior de reparación.
                    Asegúrate de haber verificado físicamente el arreglo.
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
                disabled={submitting}
                onClick={confirmHumanDecision}
              >
                {pendingDecision.decision === "APPROVE_CLOSE"
                  ? "Confirmar cierre"
                  : "Confirmar reapertura"}
              </button>
            </div>
          </div>
        </div>
      )}

      <nav className="bottom-nav" aria-label="Navegación Encargado de Obra">
        <div className="bottom-nav-inner">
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
            <span>Desempeño</span>
          </button>
        </div>
      </nav>
    </div>
  );
}
