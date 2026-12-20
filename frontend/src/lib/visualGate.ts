import type {
  ControlInstance,
  Observation,
  QueuedOperation,
  VisualAlignmentResult,
  VisualValidationStatus,
} from "../types";

export type { VisualAlignmentResult, VisualValidationStatus };

/** Extrae y normaliza el contrato VisualAlignmentResult desde respuestas HTTP 422/200. */
export function parseVisualAlignmentResponse(
  status: number,
  body: unknown,
  fallbackTitle?: string
): VisualAlignmentResult | null {
  if (!body || typeof body !== "object") {
    if (status === 422) {
      return {
        aligned: false,
        confidence: 0,
        detected_subject: "Elemento distinto o captura insuficiente",
        rejection_reason: `La foto no corresponde a ${fallbackTitle || "este control"}. Toma nuevamente la foto guiándote por la referencia.`,
        retry_guidance: "Revisa la Guía Visual y vuelve a capturar con buena iluminación.",
        verdict: "WRONG_OBJECT",
        visual_validation_status: "rejected_evidence",
      };
    }
    return null;
  }
  const obj = body as Record<string, unknown>;
  const verdict = typeof obj.verdict === "string" ? obj.verdict : undefined;
  const aligned =
    typeof obj.aligned === "boolean"
      ? obj.aligned
      : verdict === "MATCH" || verdict === "OFF";
  const visualStatus =
    typeof obj.visual_validation_status === "string"
      ? (obj.visual_validation_status as VisualValidationStatus)
      : undefined;
  const isRejected =
    status === 422 ||
    aligned === false ||
    verdict === "WRONG_OBJECT" ||
    verdict === "QUALITY" ||
    visualStatus === "rejected_evidence";

  if (!isRejected && !("rejection_reason" in obj)) {
    return null;
  }
  const expected =
    typeof obj.expected_subject === "string" && obj.expected_subject.trim()
      ? obj.expected_subject.trim()
      : fallbackTitle || "el elemento del control";
  const detected =
    typeof obj.detected_subject === "string" && obj.detected_subject.trim()
      ? obj.detected_subject.trim()
      : "Elemento distinto o captura insuficiente";
  const reason =
    typeof obj.rejection_reason === "string" && obj.rejection_reason.trim()
      ? obj.rejection_reason.trim()
      : typeof obj.message === "string" && obj.message.trim()
        ? obj.message.trim()
        : typeof obj.detail === "string" && obj.detail.trim()
          ? obj.detail.trim()
          : `La foto no corresponde a ${expected}. Detectado: ${detected}. Toma nuevamente la foto guiándote por la referencia.`;
  const guidance =
    typeof obj.retry_guidance === "string" && obj.retry_guidance.trim()
      ? obj.retry_guidance.trim()
      : "Acércate, enfoca el elemento completo y guíate por la Guía Visual.";

  return {
    aligned: false,
    confidence: typeof obj.confidence === "number" ? obj.confidence : 0,
    detected_subject: detected,
    rejection_reason: reason,
    retry_guidance: guidance,
    expected_subject: expected,
    guide_id: typeof obj.guide_id === "string" ? obj.guide_id : null,
    verdict,
    visual_validation_status:
      visualStatus ??
      (verdict === "UNCERTAIN" || verdict === "UNAVAILABLE"
        ? "pending_visual_verification"
        : "rejected_evidence"),
    message: typeof obj.message === "string" ? obj.message : reason,
  };
}

/** Construye la alerta legible para InspectorWorkspace destacando Guía Visual. */
export function formatVisualRejectionAlert(
  rejection: VisualAlignmentResult,
  fallbackTitle?: string
): string {
  const expected = rejection.expected_subject || fallbackTitle || "el elemento solicitado";
  const detected = rejection.detected_subject || "otro elemento";
  if (rejection.rejection_reason && /no corresponde/i.test(rejection.rejection_reason)) {
    return rejection.rejection_reason;
  }
  return `La foto no corresponde a ${expected}. Detectado: ${detected}. Toma nuevamente la foto guiándote por la referencia.`;
}

/** Evalúa guardas HITL en UI antes de permitir confirmar cierre de un hallazgo. */
export function hitlCloseBlockers(
  obs: Observation,
  controls?: ControlInstance[]
): string[] {
  const blockers: string[] = [];
  const afterUrl = (obs.evidence_after_url ?? "").trim();
  const hasAfterImg =
    afterUrl.length > 0 && !afterUrl.toLowerCase().endsWith(".wav");

  if (!hasAfterImg) {
    blockers.push("Falta fotografía posterior de reparación válida antes del cierre HITL.");
  }
  if (obs.status === "REJECTED_CLOSURE") {
    blockers.push("La evidencia posterior fue rechazada; sube una nueva fotografía alineada.");
  }
  if (obs.requires_recapture || obs.visual_validation_status === "rejected_evidence") {
    blockers.push("El hallazgo requiere recaptura de evidencia visual antes de cerrar.");
  } else if (obs.visual_validation_status === "pending_visual_verification") {
    blockers.push("La evidencia visual sigue pendiente de verificación.");
  } else if (obs.visual_validation_status === "pending_sync") {
    blockers.push("La evidencia offline aún está pendiente de sincronización.");
  }
  if (controls && obs.instance_id) {
    const linked = controls.find((c) => c.instance_id === obs.instance_id);
    if (
      linked &&
      (linked.requires_recapture ||
        linked.visual_validation_status === "rejected_evidence" ||
        linked.visual_validation_status === "pending_visual_verification")
    ) {
      blockers.push("El control asociado tiene evidencia pendiente o rechazada; requiere recaptura.");
    }
  }
  return blockers;
}

/** Identifica operaciones previas en revisión/error del mismo control para destrabar la cola. */
export function staleControlReviewOpIds(
  queue: QueuedOperation[],
  instanceId: string
): string[] {
  return queue
    .filter(
      (op) =>
        op.kind === "EVALUATE_CONTROL" &&
        op.instance_id === instanceId &&
        ["NEEDS_REVIEW", "CONFLICT", "DEAD_LETTER"].includes(op.sync_state)
    )
    .map((op) => op.op_id);
}

/** Una respuesta vacía o una captura manual nunca acreditan una lectura del modelo. */
export function photoReviewMode(status: number, body: unknown) {
  if (status !== 200 || !body || typeof body !== "object") return "pending";
  const r = body as Record<string, unknown>;
  if (r.verdict === "OFF") return "manual";
  return r.verdict === "MATCH" && r.aligned === true &&
    r.visual_validation_status === "aligned" && r.second_read === true
    ? "verified" : "pending";
}
