import type {
  ControlInstance,
  ControlState,
  EvidenceKind,
  ProtocolsPayload,
} from "../types";

export type TaskCategory = "acoustic" | "physical" | "visual";

export interface TaskCategoryMeta {
  category: TaskCategory;
  label: string;
  className: string;
  quickChips: string[];
}

const ROOM_FALLBACK_LABELS: Record<string, string> = {
  BANO_PRINCIPAL: "Baño principal",
  BANO_VISITAS: "Baño visitas",
  COCINA: "Cocina",
  DORMITORIO_PRINCIPAL: "Dormitorio principal",
  LIVING_COMEDOR: "Living comedor",
  TERRAZA: "Terraza",
  LOGGIA: "Loggia",
};

const CONTROL_STATE_LABELS: Record<ControlState, string> = {
  PENDING: "Pendiente",
  INCOMPLETE: "Falta evidencia",
  DEFERRED: "Postergado",
  CONFORMANT: "Conforme",
  OBSERVED: "Con hallazgo",
  NOT_APPLICABLE: "No aplica",
};

const REVIEW_STATUS_LABELS: Record<string, string> = {
  PENDING_REVIEW: "Pendiente de revisión",
  UNDER_REMEDIATION: "En reparación",
  CLOSURE_EVIDENCE_ATTACHED: "Cierre por validar",
  CLOSED_BY_HUMAN: "Cerrado verificado",
  CLOSED_APPROVED: "Cerrado verificado",
  REOPENED: "Reabierto",
};

const EVIDENCE_LABELS: Record<EvidenceKind, string> = {
  AUDIO_TAP: "Prueba de golpe (5 s)",
  PHOTO: "Foto del paño",
  PHYSICAL_CONFIRM: "Prueba física confirmada",
};

const DELIVERY_STATUS_LABELS: Record<string, string> = {
  LOCAL_ONLY: "En bandeja · Sin envío externo",
  ALERT_SENT: "Enviado por Telegram",
  PENDING_DISPATCH: "En cola de envío",
  PENDING_RECIPIENT: "Falta encargado asignado",
  DELIVERY_FAILED: "Error de envío (reintentable)",
  DELIVERY_UNCERTAIN: "Envío incierto (verificar)",
  EXPIRED_OFFLINE: "TTL expirado · En acta",
  DELIVERED: "Recibido en bandeja",
  SENT: "Enviado a bandeja",
  FAILED: "Error de envío (reintentable)",
  DRY_RUN_SENT: "Simulado en bandeja",
  EXPIRED: "Envío expirado (reintentable)",
};

const ACOUSTIC_LABELS: Record<string, string> = {
  HOLLOW_SUSPECTED: "Predominan las frecuencias bajas. Revisar la pieza.",
  SOLID_LIKELY: "Predominan las frecuencias altas. Confirmar en terreno.",
  INCONCLUSIVE_NOISE: "Resultado no concluyente",
  INCONCLUSIVE: "Resultado no concluyente",
  SILENCE_OR_LOW_SIGNAL: "Audio muy bajo, repetir golpe",
  CLIPPING: "Audio saturado, alejar un poco",
};

const CERTAINTY_LABELS: Record<string, string> = {
  ALTA: "Alta",
  MEDIA: "Media",
  BAJA: "Baja",
  HIGH: "Alta",
  MEDIUM: "Media",
  LOW: "Baja",
  INSUFFICIENT_DATA: "Muestra insuficiente",
};

const RECOMMENDATION_LABELS: Record<string, string> = {
  RECONTRATAR: "Apto para recontratación",
  CON_CONDICIONES: "Recontratar con condiciones",
  NO_RECONTRATAR: "No recontratar",
  MUESTRA_INSUFICIENTE: "Muestra insuficiente",
  REHIRE: "Apto para recontratación",
  CONDITIONAL: "Recontratar con seguimiento",
  REVIEW: "Revisar antecedentes",
  INSUFFICIENT_DATA: "Sin base suficiente",
};

const SPECIALTY_LABELS: Record<string, string> = {
  REVESTIMIENTOS: "Revestimientos",
  GASFITERIA_SELLOS: "Gasfitería y sellos",
  ELECTRICIDAD: "Electricidad",
  MUEBLES_TERMINACIONES: "Muebles y terminaciones",
  TERMINACIONES_GENERALES: "Terminaciones generales",
};

function titleCaseCode(code: string): string {
  return code
    .toLowerCase()
    .split("_")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

/**
 * Devuelve el nombre legible en español de un recinto.
 */
export function formatRoomName(
  code: string,
  protocols?: ProtocolsPayload | null
): string {
  const fromProto = protocols?.rooms?.[code]?.room_name;
  if (fromProto) return fromProto;
  return ROOM_FALLBACK_LABELS[code] ?? titleCaseCode(code);
}

/**
 * Devuelve el título legible de un paso de inspección a partir del protocolo.
 */
export function formatStepTitle(
  stepCode: string,
  roomCode?: string,
  protocols?: ProtocolsPayload | null
): string {
  if (protocols) {
    if (roomCode && protocols.rooms[roomCode]) {
      const found = protocols.rooms[roomCode].steps.find(
        (s) => s.step_code === stepCode
      );
      if (found) return found.title;
    }
    for (const room of Object.values(protocols.rooms)) {
      const found = room.steps.find((s) => s.step_code === stepCode);
      if (found) return found.title;
    }
  }
  return titleCaseCode(stepCode);
}

/**
 * Traduce el estado de un control de inspección a lenguaje de obra chileno.
 */
export function formatControlState(state: ControlState | string): string {
  return CONTROL_STATE_LABELS[state as ControlState] ?? titleCaseCode(state);
}

/**
 * Traduce el estado de revisión humana de un hallazgo.
 */
export function formatReviewStatus(status: string): string {
  return REVIEW_STATUS_LABELS[status] ?? titleCaseCode(status);
}

/**
 * Traduce el tipo de evidencia requerida.
 */
export function formatEvidenceKind(kind: EvidenceKind): string {
  return EVIDENCE_LABELS[kind] ?? titleCaseCode(kind);
}

/**
 * Traduce la severidad del control.
 */
export function formatSeverity(severity: "CRITICAL" | "HIGH" | string): string {
  if (severity === "CRITICAL") return "Crítico";
  if (severity === "HIGH") return "Alto";
  return titleCaseCode(severity);
}

/**
 * Traduce el estado de entrega de informes o avisos.
 */
export function formatDeliveryStatus(status: string): string {
  return DELIVERY_STATUS_LABELS[status] ?? titleCaseCode(status);
}

/**
 * Traduce la clasificación acústica FFT a texto no vinculante en español.
 */
export function formatAcousticResult(classification: string | null): string {
  if (!classification) return "Sin análisis de audio";
  return ACOUSTIC_LABELS[classification] ?? titleCaseCode(classification);
}

/**
 * Traduce el nivel de certeza del módulo histórico de desempeño.
 */
export function formatCertainty(level: string): string {
  return CERTAINTY_LABELS[level] ?? titleCaseCode(level);
}

/**
 * Traduce la recomendación histórica del módulo complementario.
 */
export function formatRecommendation(rec: string): string {
  return RECOMMENDATION_LABELS[rec] ?? titleCaseCode(rec);
}

/**
 * Clasifica un paso de inspección para diferenciar color, ícono y chips rápidos.
 */
export function getTaskCategory(ctrl: ControlInstance): TaskCategoryMeta {
  if (ctrl.required_evidence.includes("AUDIO_TAP")) {
    return {
      category: "acoustic",
      label: "Prueba acústica + foto",
      className: "task-cat-acoustic",
      quickChips: [
        "Suena distinto en borde",
        "Palmeta suelta",
        "Fragua incompleta",
      ],
    };
  }
  if (ctrl.required_evidence.includes("PHYSICAL_CONFIRM")) {
    return {
      category: "physical",
      label: "Prueba física + foto",
      className: "task-cat-physical",
      quickChips: [
        "No dispara diferencial",
        "Tapa suelta o sin sello",
        "Falta rotulación",
      ],
    };
  }
  return {
    category: "visual",
    label: "Control visual + foto",
    className: "task-cat-visual",
    quickChips: [
      "Sello discontinuo",
      "Filtración visible",
      "Desnivel fuera de norma",
    ],
  };
}

/**
 * Indica si una URL apunta a una imagen renderizable en <img>.
 */
export function isImageUrl(url: string | null | undefined): boolean {
  if (!url) return false;
  const clean = url.split("?")[0].toLowerCase();
  return (
    clean.endsWith(".jpg") ||
    clean.endsWith(".jpeg") ||
    clean.endsWith(".png") ||
    clean.endsWith(".webp") ||
    clean.startsWith("blob:") ||
    clean.startsWith("data:image/")
  );
}

/**
 * Indica si una URL apunta a un archivo de audio reproducible en <audio>.
 */
export function isAudioUrl(url: string | null | undefined): boolean {
  if (!url) return false;
  const clean = url.split("?")[0].toLowerCase();
  return (
    clean.endsWith(".wav") ||
    clean.endsWith(".mp3") ||
    clean.endsWith(".m4a") ||
    clean.endsWith(".webm")
  );
}

/**
 * Traduce códigos de calidad de foto del cliente a indicaciones claras de terreno.
 */
export function formatPhotoIssues(issues: string[]): string {
  if (issues.length === 0) return "Revisa el encuadre y vuelve a intentar.";
  return issues
    .map((issue) => {
      const lower = issue.toLowerCase();
      if (lower.includes("movid") || lower.includes("movimiento")) {
        return "Foto movida: afirma el pulso y repite la toma";
      }
      if (lower.includes("borros") || lower.includes("nitid") || lower.includes("blur")) {
        return "Imagen borrosa: apoya bien el pulso y acércate";
      }
      if (lower.includes("oscur") || lower.includes("brillo") || lower.includes("dark")) {
        return "Poca luz: busca iluminación o activa el flash";
      }
      if (lower.includes("sobre") || lower.includes("quemad") || lower.includes("bright")) {
        return "Mucha luz directa: evita reflejos en el paño";
      }
      if (lower.includes("resolu")) {
        return "Imagen muy pequeña: toma la foto con la cámara";
      }
      return issue;
    })
    .join(" · ");
}

/**
 * Formatea una fecha ISO corta en horario local de Chile.
 */
export function formatShortDate(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("es-CL", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatSpecialtyName(code: string): string {
  return SPECIALTY_LABELS[code] ?? titleCaseCode(code);
}

export function formatClp(amount: number): string {
  return new Intl.NumberFormat("es-CL", {
    style: "currency",
    currency: "CLP",
    maximumFractionDigits: 0,
  }).format(amount);
}

export function formatSlaLabel(
  slaState: string,
  remainingHours: number | null
): { text: string; tone: "danger" | "warn" | "ok" | "neutral" } {
  if (slaState === "OVERDUE") {
    const overdueH = remainingHours !== null ? Math.abs(remainingHours).toFixed(1) : "";
    return {
      text: overdueH ? `SLA vencido (-${overdueH} h)` : "SLA vencido",
      tone: "danger",
    };
  }
  if (slaState === "DUE_SOON") {
    return {
      text: remainingHours !== null ? `Vence en ${remainingHours.toFixed(1)} h` : "Por vencer",
      tone: "warn",
    };
  }
  if (slaState === "ON_TRACK") {
    return {
      text: remainingHours !== null ? `En plazo (${remainingHours.toFixed(1)} h)` : "En plazo",
      tone: "ok",
    };
  }
  if (slaState === "CLOSED") return { text: "Cerrado", tone: "ok" };
  return { text: "Sin SLA", tone: "neutral" };
}
