// Vista previa local del entrecruce normativo, para que el inspector vea el
// resultado sugerido en terreno aun sin señal. Es espejo de
// aguila/domain/normative_checks.py: el backend recalcula y su resultado es el
// que queda en el hallazgo y el informe. Mantener ambos alineados.
import type {
  NormativeCheckDef,
  NormativeCheckResult,
  NormativeInputs,
  NormativeMeasureSpec,
  NormativeOutcome,
} from "../types";

const EPS = 1e-9;

export const OUTCOME_LABELS: Record<NormativeOutcome, string> = {
  CUMPLE: "Cumple (sugerido)",
  NO_CUMPLE: "No cumple (sugerido)",
  REQUIERE_REVISION: "Requiere revisión",
  NO_APLICA: "No aplica",
};

const METODO_MOTIVO: Record<string, string> = {
  visual: "Regla de verificación visual: la confirma el inspector o un profesional.",
  documental: "Regla documental: requiere plano, ficha o certificado; no se concluye en terreno.",
  mixta: "Regla mixta: además de la medida, tiene una parte visual o documental por confirmar.",
};

/** Acepta coma o punto decimal ("2,35" o "2.35"). Vacío o inválido → null. */
export function parseMeasure(raw: string | undefined): number | null {
  if (raw === undefined) return null;
  const text = raw.trim().replace(",", ".");
  if (!text || !/^\d+(\.\d+)?$/.test(text)) return null;
  const n = Number(text);
  return Number.isFinite(n) ? n : null;
}

function fmt(n: number): string {
  return n.toFixed(3).replace(/\.?0+$/, "").replace(".", ",");
}

function compare(spec: NormativeMeasureSpec, value: number): [boolean | null, string] {
  const lim = fmt(spec.limit);
  const val = fmt(value);
  if (spec.comparator === "min") {
    const ok = value >= spec.limit - EPS;
    return [ok, `${val} ${spec.unit} ${ok ? "≥" : "<"} mínimo ${lim} ${spec.unit}`];
  }
  if (spec.comparator === "max") {
    const ok = value <= spec.limit + EPS;
    return [ok, `${val} ${spec.unit} ${ok ? "≤" : ">"} máximo ${lim} ${spec.unit}`];
  }
  if (spec.comparator === "range" && spec.limit_max != null) {
    const top = fmt(spec.limit_max);
    const ok = value >= spec.limit - EPS && value <= spec.limit_max + EPS;
    return [ok, `${val} ${spec.unit} ${ok ? "dentro" : "fuera"} del rango ${lim}–${top} ${spec.unit}`];
  }
  if (Math.abs(value - spec.limit) <= EPS) return [true, `${val} ${spec.unit} = ${lim} ${spec.unit}`];
  return [
    null,
    `${val} ${spec.unit} distinto de ${lim} ${spec.unit}; la norma fija ese valor sin tolerancia publicada, lo define el revisor`,
  ];
}

export function evaluateRule(def: NormativeCheckDef, input?: NormativeInputs[string]): NormativeCheckResult {
  const aplica = input?.aplica ?? true;
  const measures = def.measures.map((spec) => {
    const value = aplica ? parseMeasure(input?.valores?.[spec.key]) : null;
    const [ok, detail] = value === null ? [null, "Sin medición"] : compare(spec, value);
    return { ...spec, value, ok, detail };
  });
  let outcome: NormativeOutcome;
  let motivo: string;
  if (!aplica) {
    outcome = "NO_APLICA";
    motivo = "El inspector indicó que la regla no aplica a este elemento.";
  } else if (measures.some((m) => m.ok === false)) {
    outcome = "NO_CUMPLE";
    motivo = measures.filter((m) => m.ok === false).map((m) => m.detail).join("; ") + ".";
  } else if (def.metodo !== "medicion") {
    outcome = "REQUIERE_REVISION";
    motivo = METODO_MOTIVO[def.metodo] ?? "Requiere revisión de un profesional.";
  } else if (!measures.length) {
    outcome = "REQUIERE_REVISION";
    motivo = "Sin medidas definidas para contrastar en terreno.";
  } else if (measures.some((m) => m.ok === null)) {
    outcome = "REQUIERE_REVISION";
    const pending = measures.filter((m) => m.value === null).map((m) => m.label);
    motivo = pending.length
      ? `Falta medir: ${pending.join(", ")}.`
      : measures.filter((m) => m.ok === null).map((m) => m.detail).join("; ") + ".";
  } else if (def.parte_visual) {
    outcome = "REQUIERE_REVISION";
    motivo = `Medidas dentro del requisito; falta verificar: ${def.parte_visual}.`;
  } else {
    outcome = "CUMPLE";
    motivo = "Todas las medidas dentro del requisito de la regla en borrador.";
  }
  return {
    rule_id: def.rule_id,
    revision: def.revision,
    source_id: def.source_id,
    article: def.article,
    metodo: def.metodo,
    requisito: def.requisito,
    outcome,
    outcome_label: OUTCOME_LABELS[outcome],
    motivo,
    measures,
    is_suggestion: true,
    is_draft: def.is_draft,
  };
}

export function measurementBlocker(results: NormativeCheckResult[]): string | null {
  for (const rule of results) {
    if (rule.outcome === "NO_APLICA") continue;
    const pending = rule.measures.find(m => m.value == null || m.ok !== true);
    if (pending) {
      return pending.value == null
        ? `Falta medir: ${pending.label}. Completa la medida o salta este control por ahora.`
        : `Revisa la medida: ${pending.label}. Si hay un problema, regístralo.`;
    }
    if (rule.outcome === "NO_CUMPLE") return `Revisa la regla ${rule.rule_id}.`;
  }
  return null;
}

export function evaluateStep(defs: NormativeCheckDef[], inputs: NormativeInputs): NormativeCheckResult[] {
  return defs.map((d) => evaluateRule(d, inputs[d.rule_id]));
}

/** Convierte lo escrito por el inspector al JSON que espera el backend. */
export function serializeInputs(defs: NormativeCheckDef[], inputs: NormativeInputs): string {
  const out: Record<string, { aplica: boolean; valores: Record<string, number> }> = {};
  for (const def of defs) {
    const given = inputs[def.rule_id];
    if (!given) continue;
    const valores: Record<string, number> = {};
    for (const spec of def.measures) {
      const n = parseMeasure(given.valores[spec.key]);
      if (n !== null) valores[spec.key] = n;
    }
    if (!given.aplica || Object.keys(valores).length) out[def.rule_id] = { aplica: given.aplica, valores };
  }
  return Object.keys(out).length ? JSON.stringify(out) : "";
}

export function outcomeBadgeClass(outcome: NormativeOutcome): string {
  return { CUMPLE: "ok", NO_CUMPLE: "danger", REQUIERE_REVISION: "warn", NO_APLICA: "neutral" }[outcome];
}
