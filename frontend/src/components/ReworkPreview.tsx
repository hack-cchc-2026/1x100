import { useState } from "react";
import type { Observation } from "../types";
import { formatSeverity } from "../lib/labels";

const SPECIALTIES: Record<string, string> = {
  REVESTIMIENTOS: "Revestimientos",
  GASFITERIA_SELLOS: "Gasfitería y sellos",
  MUEBLES_TERMINACIONES: "Muebles y terminaciones",
  ELECTRICIDAD: "Electricidad",
  TERMINACIONES_GENERALES: "Terminaciones generales",
};

export function specialtyLabel(value: string): string {
  return SPECIALTIES[value] ?? "Especialidad por confirmar";
}

function isOpen(obs: Observation): boolean {
  return obs.review_status !== "CLOSED_BY_HUMAN" && obs.status !== "VERIFIED_CLOSED";
}

function needsReview(obs: Observation): boolean {
  return !obs.contract_match_verified || !obs.subcontractor_id || !SPECIALTIES[obs.specialty] ||
    obs.evidence_pending || !obs.evidence_before_url;
}

export function groupOpenObservations(observations: Observation[]) {
  const ordered = observations.filter(isOpen).sort((a, b) =>
    Number(b.severity === "CRITICAL") - Number(a.severity === "CRITICAL") ||
    a.unit_id.localeCompare(b.unit_id) || a.observation_id.localeCompare(b.observation_id));
  const groups = new Map<string, Observation[]>();
  const review = ordered.filter(needsReview);
  if (review.length) groups.set("Requiere revisión", review);
  for (const obs of ordered.filter(obs => !needsReview(obs))) {
    const label = specialtyLabel(obs.specialty);
    const group = groups.get(label) ?? [];
    group.push(obs);
    groups.set(label, group);
  }
  return [...groups.entries()];
}

// Only expose references to evidence from the authenticated API, never arbitrary URLs.
function evidenceReference(url: string): string | null {
  return /^\/api\/v1\/evidence\/[A-Za-z0-9_-]+\.(?:jpg|jpeg|wav)$/i.test(url) ? url : null;
}

function safeAction(specialty: string): string {
  if (specialty === "ELECTRICIDAD") return "Coordinar revisión y corrección por personal autorizado. Adjuntar evidencia para revisión humana.";
  if (specialty === "GASFITERIA_SELLOS") return "Coordinar revisión sanitaria y corrección por personal autorizado. Adjuntar evidencia para revisión humana.";
  return "Coordinar la corrección de la terminación observada y adjuntar evidencia para revisión del encargado.";
}

function acceptableDescription(text: string): boolean {
  const normalized = text.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
  // Free text is written by the reviewer. Reject obvious confidential and unsafe content.
  return text.trim().length > 0 && text.length <= 300 &&
    !/\$|\b(?:clp|monto|precio|retencion|garantia|scorecard|f\s*30\s*-?\s*1|estado\s+de\s+pago|nota\s+interna)\b/.test(normalized) &&
    !/\b(?:presuriz\w*|ridaa[- ]r03|ric[- ]e0[47]|(?:abr\w*|destap\w*|desmont\w*|retir\w*)\b[^.!?]{0,70}\b(?:tablero|caja)s?\b|(?:toc\w*|manipul\w*)\b[^.!?]{0,50}\b(?:conductor|cable)(?:es|s)?)\b/.test(normalized);
}

export function ReworkPreview({observations}: {observations: Observation[]}) {
  const [contractor, setContractor] = useState("");
  const [descriptions, setDescriptions] = useState<Record<string, string>>({});
  const [included, setIncluded] = useState<Record<string, boolean>>({});
  const [copyMessage, setCopyMessage] = useState("");
  const eligible = observations.filter(obs => isOpen(obs) && !needsReview(obs));
  const contractors = [...new Set(eligible.map(obs => obs.subcontractor_id))].sort();
  const candidates = eligible.filter(obs => obs.subcontractor_id === contractor);
  const selected = candidates.filter(obs => included[obs.observation_id]);
  const ready = selected.length > 0 && selected.every(obs =>
    acceptableDescription(descriptions[obs.observation_id] ?? "") && evidenceReference(obs.evidence_before_url));
  // Explicit allowlist; no serialization of the internal Observation object.
  const draft = ready ? selected.map(obs => ({
    id: obs.observation_id,
    recinto: `${obs.unit_id} · ${obs.room_label || obs.room_code}`,
    especialidad: specialtyLabel(obs.specialty),
    descripcion: descriptions[obs.observation_id].trim(),
    accion: safeAction(obs.specialty),
    severidad: formatSeverity(obs.severity),
    evidencia: evidenceReference(obs.evidence_before_url),
  })) : [];
  const text = draft.map(item => [
    `Hallazgo ${item.id}`, `Recinto: ${item.recinto}`, `Especialidad: ${item.especialidad}`,
    `Descripción: ${item.descripcion}`, `Acción: ${item.accion}`, `Severidad: ${item.severidad}`,
    `Evidencia: ${item.evidencia}`,
  ].join("\n")).join("\n\n");

  return <details className="card" style={{marginBottom:12}}>
    <summary><strong>Borrador de orden de retrabajo</strong></summary>
    <p className="muted-text">Selecciona un subcontratista y redacta una descripción apta para compartir. Revisa la evidencia antes de incluirla.</p>
    <label>Subcontratista
      <select value={contractor} onChange={e => {
        setContractor(e.target.value); setDescriptions({}); setIncluded({}); setCopyMessage("");
      }}>
        <option value="">Seleccionar</option>
        {contractors.map(id => <option key={id} value={id}>{id}</option>)}
      </select>
    </label>
    {contractors.length === 0 && <p>Faltan hallazgos con contrato y evidencia verificados.</p>}
    {candidates.map(obs => {
      const id = obs.observation_id;
      const evidence = evidenceReference(obs.evidence_before_url);
      return <div key={id} style={{marginTop:12}}>
        <strong>{obs.unit_id} · {obs.room_label || obs.room_code}</strong>
        <div className="muted-text">{specialtyLabel(obs.specialty)} · {formatSeverity(obs.severity)}</div>
        {evidence && <a href={evidence} target="_blank" rel="noreferrer">Revisar evidencia inicial</a>}
        <label htmlFor={`rework-${id}`}>Descripción revisada (sin datos personales ni financieros)</label>
        <textarea id={`rework-${id}`} value={descriptions[id] ?? ""} maxLength={300}
          onChange={e => {setDescriptions(old => ({...old, [id]:e.target.value})); setIncluded(old => ({...old, [id]:false})); setCopyMessage("");}} />
        <p className="muted-text">{safeAction(obs.specialty)}</p>
        <label><input type="checkbox" checked={!!included[id]} disabled={!evidence || !acceptableDescription(descriptions[id] ?? "")}
          onChange={e => {setIncluded(old => ({...old, [id]:e.target.checked})); setCopyMessage("");}} /> Incluir tras revisar descripción y evidencia</label>
      </div>;
    })}
    {ready && <>
      <label htmlFor="rework-draft">Vista previa para {contractor}</label>
      <textarea id="rework-draft" readOnly value={`BORRADOR · Requiere revisión humana\n\n${text}`} rows={8} style={{width:"100%"}} />
      <button type="button" className="btn btn-compact" onClick={async () => {
        try { await navigator.clipboard.writeText(`BORRADOR · Requiere revisión humana\n\n${text}`); setCopyMessage("Borrador copiado."); }
        catch { setCopyMessage("Selecciona y copia el texto de la vista previa manualmente."); }
      }}>Copiar borrador revisado</button>
      {copyMessage && <p role="status">{copyMessage}</p>}
    </>}
  </details>;
}
