import { useState } from "react";
import { Scale } from "lucide-react";
import { evaluateStep, outcomeBadgeClass, tramoOptions } from "../lib/normativeCheck";
import type { NormativeCheckDef, NormativeCheckResult, NormativeInputs, NormativeTramo } from "../types";

interface NormativeCheckPanelProps {
  defs: NormativeCheckDef[];
  inputs: NormativeInputs;
  notice: string | null;
  onChange: (next: NormativeInputs) => void;
}

/**
 * Entrecruce normativo del control activo: el inspector elige con un toque el
 * tramo de lo medido (o anota la cifra si quiere) y ve
 * la sugerencia (cumple / no cumple / requiere revisión). No es dictamen: el
 * encargado la confirma o la descarta en su bandeja.
 */
export function NormativeCheckPanel({ defs, inputs, notice, onChange }: NormativeCheckPanelProps) {
  const [typing, setTyping] = useState<Record<string, boolean>>({});
  if (!defs.length) return null;
  const results = evaluateStep(defs, inputs);
  const anyFail = results.some((r) => r.outcome === "NO_CUMPLE");

  function update(ruleId: string, patch: Partial<NormativeInputs[string]>) {
    const prev = inputs[ruleId] ?? { aplica: true, valores: {} };
    onChange({ ...inputs, [ruleId]: { ...prev, ...patch } });
  }

  return (
    <section className="norm-panel" aria-labelledby="norm-panel-title">
      <h3 id="norm-panel-title" className="norm-panel-title">
        <Scale size={18} aria-hidden="true" />
        Verificación normativa
        <span className="badge neutral">Examen de referencia</span>
      </h3>
      {notice && <p className="norm-notice">{notice}</p>}

      {defs.map((def, i) => {
        const res = results[i];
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
      })}

      {anyFail && (
        <div className="banner warn" role="status">
          La medición sugiere que no cumple. Si lo confirmas en terreno, marca el control como Observado.
        </div>
      )}
    </section>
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
