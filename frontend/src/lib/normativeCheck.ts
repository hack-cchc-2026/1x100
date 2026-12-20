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
  NormativeTramo,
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

export const MOTIVO_VISTO_CUMPLE =
  "Visto, cumple: el inspector declaró verificada en terreno la parte visual de la regla.";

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

/** Precisión de huincha por unidad; espejo de MARGEN_POR_UNIDAD en el backend. */
const MARGEN_POR_UNIDAD: Record<string, number> = { mm: 1, cm: 0.1, m: 0.01 };

export function margenOf(spec: NormativeMeasureSpec): number {
  if (spec.comparator === "range" || spec.comparator === "target") return 0;
  return spec.margen ?? MARGEN_POR_UNIDAD[spec.unit] ?? 0;
}

/** Botones que ve el inspector para una medida, en orden. */
export function tramoOptions(spec: NormativeMeasureSpec): Array<{ tramo: NormativeTramo; label: string }> {
  const u = spec.unit;
  const lim = fmt(spec.limit);
  if (spec.comparator === "target") {
    return [
      { tramo: "si", label: `Sí, ${lim} ${u}` },
      { tramo: "no", label: "No" },
    ];
  }
  if (spec.comparator === "range" && spec.limit_max != null) {
    const top = fmt(spec.limit_max);
    return [
      { tramo: "bajo", label: `Menos de ${lim}` },
      { tramo: "medio", label: `${lim} a ${top} ${u}` },
      { tramo: "sobre", label: `Más de ${top}` },
    ];
  }
  const b = margenOf(spec);
  if (b === 0) {
    return spec.comparator === "min"
      ? [
          { tramo: "bajo", label: `Menos de ${lim} ${u}` },
          { tramo: "sobre", label: `${lim} ${u} o más` },
        ]
      : [
          { tramo: "bajo", label: `${lim} ${u} o menos` },
          { tramo: "sobre", label: `Más de ${lim} ${u}` },
        ];
  }
  const lo = fmt(spec.limit - b);
  const hi = fmt(spec.limit + b);
  return [
    { tramo: "bajo", label: `Menos de ${lo}` },
    { tramo: "medio", label: `${lo} a ${hi} ${u}` },
    { tramo: "sobre", label: `Más de ${hi}` },
  ];
}

function compareTramo(spec: NormativeMeasureSpec, tramo: NormativeTramo): [boolean | null, string] {
  const u = spec.unit;
  const lim = fmt(spec.limit);
  const b = margenOf(spec);
  const lo = fmt(spec.limit - b);
  const hi = fmt(spec.limit + b);
  if (spec.comparator === "target") {
    return tramo === "si"
      ? [true, `Declarado igual a ${lim} ${u}`]
      : [null, `Declarado distinto de ${lim} ${u}; la norma fija ese valor sin tolerancia publicada, lo define el revisor`];
  }
  if (spec.comparator === "range" && spec.limit_max != null) {
    const top = fmt(spec.limit_max);
    if (tramo === "medio") return [true, `Declarado dentro del rango ${lim}–${top} ${u}`];
    const side = tramo === "bajo" ? `menos de ${lim}` : `más de ${top}`;
    return [false, `Declarado ${side} ${u}, fuera del rango ${lim}–${top} ${u}`];
  }
  if (tramo === "medio") {
    return [null, `Declarado entre ${lo} y ${hi} ${u}, en el límite de ${lim} ${u}: mide con precisión`];
  }
  if (spec.comparator === "min") {
    if (tramo === "bajo") return [false, `Declarado menos de ${lo} ${u} < mínimo ${lim} ${u}`];
    return [true, `Declarado ${b ? `más de ${hi}` : `${lim} o más`} ${u} ≥ mínimo ${lim} ${u}`];
  }
  if (tramo === "sobre") return [false, `Declarado más de ${hi} ${u} > máximo ${lim} ${u}`];
  return [true, `Declarado ${b ? `menos de ${lo}` : `${lim} o menos`} ${u} ≤ máximo ${lim} ${u}`];
}

export function evaluateRule(def: NormativeCheckDef, input?: NormativeInputs[string]): NormativeCheckResult {
  const aplica = input?.aplica ?? true;
  const measures = def.measures.map((spec) => {
    const value = aplica ? parseMeasure(input?.valores?.[spec.key]) : null;
    // Una cifra escrita manda sobre el tramo.
    const tramo = aplica && value === null ? input?.tramos?.[spec.key] ?? null : null;
    const [ok, detail]: [boolean | null, string] =
      value !== null ? compare(spec, value) : tramo ? compareTramo(spec, tramo) : [null, "Sin medición"];
    return { ...spec, margen: margenOf(spec), value, tramo, ok, detail };
  });
  const visto = aplica && Boolean(input?.visto_cumple) && Boolean(def.admite_visto_cumple);
  let outcome: NormativeOutcome;
  let motivo: string;
  if (!aplica) {
    outcome = "NO_APLICA";
    motivo = "El inspector indicó que la regla no aplica a este elemento.";
  } else if (measures.some((m) => m.ok === false)) {
    outcome = "NO_CUMPLE";
    motivo = measures.filter((m) => m.ok === false).map((m) => m.detail).join("; ") + ".";
  } else if (def.metodo !== "medicion" && !visto) {
    outcome = "REQUIERE_REVISION";
    motivo = METODO_MOTIVO[def.metodo] ?? "Requiere revisión de un profesional.";
  } else if (!measures.length && !visto) {
    outcome = "REQUIERE_REVISION";
    motivo = "Sin medidas definidas para contrastar en terreno.";
  } else if (measures.some((m) => m.ok === null)) {
    outcome = "REQUIERE_REVISION";
    const pending = measures.filter((m) => m.value === null && !m.tramo).map((m) => m.label);
    motivo = pending.length
      ? `Falta medir: ${pending.join(", ")}.`
      : measures.filter((m) => m.ok === null).map((m) => m.detail).join("; ") + ".";
  } else if (visto) {
    outcome = "CUMPLE";
    motivo = MOTIVO_VISTO_CUMPLE + (measures.length ? " Medidas dentro del requisito." : "");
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
    visto_cumple: visto,
    is_suggestion: true,
    is_draft: def.is_draft,
  };
}

export function measurementBlocker(results: NormativeCheckResult[], requiresPhoto = false): string | null {
  if (requiresPhoto && results.length && results.every(rule => rule.outcome === "NO_APLICA")) {
    return "Todas las reglas están marcadas No aplica. Revisa cuáles corresponden al control.";
  }
  for (const rule of results) {
    if (rule.outcome === "NO_APLICA") continue;
    const pending = rule.measures.find(m => m.ok !== true);
    if (pending) {
      if (pending.value == null && !pending.tramo) {
        return `Falta medir: ${pending.label}. Elige un tramo o salta este control por ahora.`;
      }
      if (pending.tramo === "medio") {
        return `${pending.label} quedó en el límite. Anota la cifra exacta o marca Tiene problema.`;
      }
      return `Revisa la medida: ${pending.label}. Si hay un problema, regístralo.`;
    }
    if (rule.outcome === "NO_CUMPLE") return `Revisa la regla ${rule.rule_id}.`;
  }
  return null;
}

export function evaluateStep(defs: NormativeCheckDef[], inputs: NormativeInputs): NormativeCheckResult[] {
  return defs.map((d) => evaluateRule(d, inputs[d.rule_id]));
}

/** Recupera las medidas y la aplicabilidad registradas en el snapshot del control. */
export function restoreNormativeInputs(checks: NormativeCheckResult[]): NormativeInputs {
  const inputs: NormativeInputs = {};
  for (const check of checks) {
    const valores: Record<string, string> = {};
    const tramos: Record<string, NormativeTramo> = {};
    for (const measure of check.measures) {
      if (measure.value != null) {
        valores[measure.key] = measure.value.toLocaleString("en-US", { useGrouping: false, maximumSignificantDigits: 21 });
      } else if (measure.tramo) {
        tramos[measure.key] = measure.tramo;
      }
    }
    inputs[check.rule_id] = {
      aplica: check.outcome !== "NO_APLICA",
      valores,
      tramos,
      ...(check.visto_cumple ? { visto_cumple: true } : {}),
    };
  }
  return inputs;
}

/** Las reglas de referencia pendientes y las exclusiones totales no equivalen a cumplimiento. */
export function normativeVerificationComplete(results: NormativeCheckResult[]): boolean {
  return results.some(result => result.outcome === "CUMPLE") &&
    results.every(result => result.outcome === "CUMPLE" || result.outcome === "NO_APLICA");
}

/** Convierte lo escrito por el inspector al JSON que espera el backend. */
export function serializeInputs(defs: NormativeCheckDef[], inputs: NormativeInputs): string {
  const out: Record<
    string,
    {
      aplica: boolean;
      valores: Record<string, number>;
      tramos?: Record<string, NormativeTramo>;
      visto_cumple?: boolean;
    }
  > = {};
  for (const def of defs) {
    const given = inputs[def.rule_id];
    if (!given) continue;
    const valores: Record<string, number> = {};
    for (const spec of def.measures) {
      const n = parseMeasure(given.valores[spec.key]);
      if (n !== null) valores[spec.key] = n;
    }
    const tramos: Record<string, NormativeTramo> = {};
    for (const spec of def.measures) {
      const t = given.tramos?.[spec.key];
      if (t && !(spec.key in valores)) tramos[spec.key] = t;
    }
    const hasTramos = Object.keys(tramos).length > 0;
    // Solo se envía donde la regla lo admite: el backend rechaza el resto.
    const visto = given.aplica && Boolean(given.visto_cumple) && Boolean(def.admite_visto_cumple);
    if (!given.aplica || Object.keys(valores).length || hasTramos || visto) {
      out[def.rule_id] = {
        aplica: given.aplica,
        valores,
        ...(hasTramos ? { tramos } : {}),
        ...(visto ? { visto_cumple: true } : {}),
      };
    }
  }
  return Object.keys(out).length ? JSON.stringify(out) : "";
}

export function outcomeBadgeClass(outcome: NormativeOutcome): string {
  return { CUMPLE: "ok", NO_CUMPLE: "danger", REQUIERE_REVISION: "warn", NO_APLICA: "neutral" }[outcome];
}
