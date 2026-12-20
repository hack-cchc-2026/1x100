import { useState } from "react";
import { ChevronDown, ChevronUp, Scale } from "lucide-react";
import { evaluateStep, measurementBlocker, normativeVerificationComplete, outcomeBadgeClass, tramoOptions } from "../lib/normativeCheck";
import { confirmNoEscape, escapeRules, splitBedroomRules, VISIBLE_ELEMENT_LABELS, type VisibleElement } from "../lib/bedroomVisualGuide";
import type { NormativeCheckDef, NormativeCheckResult, NormativeInputs, NormativeTramo } from "../types";

interface NormativeCheckPanelProps {
  defs: NormativeCheckDef[];
  inputs: NormativeInputs;
  notice: string | null;
  onChange: (next: NormativeInputs) => void;
  bedroom?: boolean;
  visualElements?: VisibleElement[];
  requiresPhoto?: boolean;
  inspectionConfirmed?: boolean;
}

/**
 * Entrecruce normativo del control activo: el inspector elige con un toque el
 * tramo de lo medido (o anota la cifra si quiere) y ve
 * la sugerencia (cumple / no cumple / requiere revisión). No es dictamen: el
 * encargado la confirma o la descarta en su bandeja.
 */
export function NormativeCheckPanel({
  defs, inputs, notice, onChange, bedroom, visualElements = [],
  requiresPhoto = false, inspectionConfirmed = false,
}: NormativeCheckPanelProps) {
  const [typing, setTyping] = useState<Record<string, boolean>>({});
  const [manualOpen, setManualOpen] = useState<boolean | null>(null);
  if (!defs.length) return null;
  const results = evaluateStep(defs, inputs);
  const blocker = measurementBlocker(results, requiresPhoto);
  const verified = !blocker && normativeVerificationComplete(results);
  const recorded = inspectionConfirmed && !blocker;
  const open = manualOpen ?? (!verified && !recorded && visualElements.length > 0);
  let status = "Referencia";
  if (verified) status = "Verificado ✓";
  else if (blocker) status = "Por completar";
  else if (recorded) status = "Revisión registrada";
  else if (defs.some(def => def.measures.length > 0)) status = "Medidas listas";
  const anyFail = results.some((r) => r.outcome === "NO_CUMPLE");

  function update(ruleId: string, patch: Partial<NormativeInputs[string]>) {
    const prev = inputs[ruleId] ?? { aplica: true, valores: {} };
    onChange({ ...inputs, [ruleId]: { ...prev, ...patch } });
  }

  function renderRule(def: NormativeCheckDef) {
    const res = results[defs.indexOf(def)];
    const given = inputs[def.rule_id] ?? { aplica: true, valores: {} };
    return (
      <article key={def.rule_id} className="norm-rule">
        <div className="row-between">
          <strong>
            {def.rule_id} · {def.article}
          </strong>
          <span className={`badge ${outcomeBadgeClass(res.outcome)}`}>{res.outcome_label}</span>
        </div>
        <p className="norm-requisito">{def.requisito}</p>
        {def.guia && <p className="muted-text">{def.guia}</p>}

        {given.aplica &&
          def.measures.map((m, j) => {
            const id = `norm-${def.rule_id}-${m.key}`;
            const typed = given.valores[m.key] ?? "";
            const chosen = given.tramos?.[m.key];
            const showInput = typing[id] || typed !== "" || res.measures[j]?.tramo === "medio";
            const pick = (tramo: NormativeTramo) => {
              const tramos = { ...(given.tramos ?? {}) };
              if (chosen === tramo) delete tramos[m.key];
              else tramos[m.key] = tramo;
              update(def.rule_id, { tramos });
            };
            return (
              <div key={m.key} className="norm-measure">
                <span id={`${id}-label`} className="norm-measure-label">
                  {m.label} ({m.unit})
                </span>
                <div className="chips-grid norm-tramos" role="group" aria-labelledby={`${id}-label`}>
                  {tramoOptions(m).map((o) => (
                    <button
                      key={o.tramo}
                      type="button"
                      className={`chip-btn ${chosen === o.tramo && !typed ? "active" : ""}`}
                      aria-pressed={chosen === o.tramo && !typed}
                      disabled={typed !== ""}
                      onClick={() => pick(o.tramo)}
                    >
                      {o.label}
                    </button>
                  ))}
                </div>
                {showInput ? (
                  <>
                    <label htmlFor={id} className="sr-only">
                      {m.label} en {m.unit}
                    </label>
                    <input
                      id={id}
                      type="text"
                      inputMode="decimal"
                      autoComplete="off"
                      placeholder={`Cifra exacta (${placeholderFor(m)})`}
                      value={typed}
                      onChange={(e) =>
                        update(def.rule_id, { valores: { ...given.valores, [m.key]: e.target.value } })
                      }
                    />
                  </>
                ) : (
                  <button
                    type="button"
                    className="btn btn-compact btn-ghost"
                    onClick={() => setTyping((prev) => ({ ...prev, [id]: true }))}
                  >
                    Anotar cifra exacta (opcional)
                  </button>
                )}
              </div>
            );
          })}

        {given.aplica && def.admite_visto_cumple && (
          <label className="norm-na norm-visto">
            <input
              type="checkbox"
              checked={Boolean(given.visto_cumple)}
              onChange={(e) => update(def.rule_id, { visto_cumple: e.target.checked })}
            />
            Visto, cumple
            {def.parte_visual ? ` (${def.parte_visual})` : ""}
          </label>
        )}

        <label className="norm-na">
          <input
            type="checkbox"
            checked={!given.aplica}
            onChange={(e) => update(def.rule_id, { aplica: !e.target.checked })}
          />
          No aplica a este elemento
        </label>
        <p className="norm-motivo" aria-live="polite">
          {res.motivo}
        </p>
      </article>
    );
  }

  const guided = bedroom && visualElements.length > 0;
  const paintFirst = guided && visualElements.includes("PAINT") && !visualElements.includes("DOOR");
  const { focused, remaining } = splitBedroomRules(defs, visualElements);
  const escape = bedroom ? escapeRules(defs) : [];
  const escapeConfirmed = escape.length > 0 && escape.every(def => inputs[def.rule_id]?.aplica === false);
  const remainingPending = remaining.filter(def => {
    const result = results[defs.indexOf(def)];
    return result.outcome !== "NO_APLICA" && result.measures.some(measure => measure.ok !== true);
  }).length;

  return (
    <details className="norm-optional ag-norm-disclosure" open={open}>
      <summary className="ag-norm-summary" onClick={(event) => {
        event.preventDefault();
        setManualOpen(!open);
      }}>
        <span>{blocker ? "Verificación normativa y tramos" : "Criterios normativos y tramos"}</span>
        <span className="ag-norm-status">
          <span className={`badge ${verified ? "ok" : blocker ? "warn" : "neutral"}`}>{status}</span>
          {open ? <ChevronUp size={16} aria-hidden="true" /> : <ChevronDown size={16} aria-hidden="true" />}
        </span>
      </summary>
      <section className="norm-panel" aria-labelledby="norm-panel-title">
        <h3 id="norm-panel-title" className="norm-panel-title">
          <Scale size={18} aria-hidden="true" />
          Verificación normativa
          <span className="badge neutral">Examen de referencia</span>
        </h3>
        {notice && <p className="norm-notice">{notice}</p>}
        {guided && (
          <div className="norm-visual-guidance" role="status">
            <strong>Elemento identificado: {visualElements.map(element => VISIBLE_ELEMENT_LABELS[element]).join(", ")}</strong>
            <p>Revisa primero los criterios de la foto. Las demás verificaciones siguen disponibles para completar el control.</p>
            {visualElements.includes("WINDOW") && <p>Comprueba personalmente apertura, cierre y ajuste de la ventana.</p>}
            {visualElements.includes("DOOR") && <p>Comprueba personalmente apertura, cierre y ajuste de la puerta.</p>}
          </div>
        )}
        {paintFirst && focused.map(renderRule)}
        {escape.length > 0 && (
          <div className="norm-visual-guidance">
            <p>Las reglas de escape solo aplican si hay una puerta o vano de escape en este control.</p>
            <button type="button" className="btn btn-ghost norm-confirm-escape" disabled={escapeConfirmed}
              onClick={() => onChange(confirmNoEscape(defs, inputs))}>
              {escapeConfirmed ? "Reglas de escape: No aplica confirmado" : "Confirmo que no hay puerta ni vano de escape"}
            </button>
          </div>
        )}
        {guided ? (
          <>
            {!paintFirst && focused.map(renderRule)}
            {remaining.length > 0 && (
              <details className="norm-other-checks">
                <summary>Otras verificaciones ({remainingPending} por completar)</summary>
                {remaining.map(renderRule)}
              </details>
            )}
          </>
        ) : defs.map(renderRule)}

        {anyFail && (
          <div className="banner warn" role="status">
            La medición sugiere que no cumple. Si lo confirmas en terreno, marca el control como Observado.
          </div>
        )}
      </section>
    </details>
  );
}

function placeholderFor(m: NormativeCheckDef["measures"][number]): string {
  const n = (x: number) => String(x).replace(".", ",");
  if (m.comparator === "range" && m.limit_max != null) return `${n(m.limit)} a ${n(m.limit_max)}`;
  return `${m.comparator === "min" ? "mín. " : m.comparator === "max" ? "máx. " : ""}${n(m.limit)}`;
}

const OUTCOME_ORDER = ["NO_CUMPLE", "REQUIERE_REVISION", "CUMPLE", "NO_APLICA"] as const;

/** Resultado del examen normativo (solo lectura) para hallazgos e informes. */
export function NormativeResults({
  checks,
  notice,
  title = "Examen normativo de referencia",
}: {
  checks: NormativeCheckResult[];
  notice?: string | null;
  title?: string;
}) {
  if (!checks.length) return null;
  const sorted = [...checks].sort(
    (a, b) => OUTCOME_ORDER.indexOf(a.outcome) - OUTCOME_ORDER.indexOf(b.outcome)
  );
  return (
    <div className="norm-results">
      <strong>{title}</strong>
      {notice && <p className="norm-notice">{notice}</p>}
      <ul>
        {sorted.map((c) => (
          <li key={c.rule_id}>
            <span className={`badge ${outcomeBadgeClass(c.outcome)}`}>{c.outcome_label}</span>{" "}
            <strong>{c.rule_id}</strong> · {c.article}
            <div className="muted-text">{c.motivo}</div>
          </li>
        ))}
      </ul>
    </div>
  );
}
