import type { NormativeCheckDef, NormativeInputs } from "../types";

export const BEDROOM_STEP = "PUERTAS_VENTANAS_Y_PINTURA";
export const VISIBLE_ELEMENT_LABELS = {
  PAINT: "Muro / pintura",
  DOOR: "Puerta",
  WINDOW: "Ventana",
} as const;
export type VisibleElement = keyof typeof VISIBLE_ELEMENT_LABELS;

const ESCAPE_RULES = new Set(["OGUC-S13", "OGUC-S14", "OGUC-S15", "OGUC-S16", "OGUC-S17"]);

export function reviewElements(review: unknown): VisibleElement[] {
  if (!review || typeof review !== "object") return [];
  const data = review as { verdict?: unknown; visible_elements?: unknown };
  if (data.verdict !== "MATCH" || !Array.isArray(data.visible_elements)) return [];
  return [...new Set(data.visible_elements.filter((value): value is VisibleElement =>
    typeof value === "string" && Object.hasOwn(VISIBLE_ELEMENT_LABELS, value)))];
}

/** The photo changes presentation only; all existing checks remain in the control. */
export function bedroomGuideElements(stepCode: string, photos: {
  isAcceptable: boolean;
  reviewPending?: boolean;
  visibleElements?: VisibleElement[];
}[]): VisibleElement[] {
  if (stepCode !== BEDROOM_STEP || !photos.length || photos.some(photo =>
    !photo.isAcceptable || photo.reviewPending || !photo.visibleElements?.length)) return [];
  return [...new Set(photos.flatMap(photo => photo.visibleElements ?? []))];
}

export function splitBedroomRules(defs: NormativeCheckDef[], elements: VisibleElement[]) {
  const focused = defs.filter(def =>
    (elements.includes("PAINT") && def.rule_id === "CDT-PIN-01") ||
    (elements.includes("DOOR") && ESCAPE_RULES.has(def.rule_id)));
  return { focused, remaining: defs.filter(def => !focused.includes(def)) };
}

export function escapeRules(defs: NormativeCheckDef[]) {
  return defs.filter(def => ESCAPE_RULES.has(def.rule_id));
}

/** Called only by the explicit inspector confirmation, never by image classification. */
export function confirmNoEscape(defs: NormativeCheckDef[], inputs: NormativeInputs): NormativeInputs {
  const next = { ...inputs };
  for (const rule of escapeRules(defs)) {
    next[rule.rule_id] = { ...(inputs[rule.rule_id] ?? { valores: {} }), aplica: false };
  }
  return next;
}
