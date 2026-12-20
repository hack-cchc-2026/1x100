import type {
  ControlInstance,
  DashboardSpecialtyStat,
  DashboardUnitCard,
  ManagerDashboardData,
} from "../types";

export type TrackerTone = "ok" | "danger" | "warn" | "info" | "neutral";

export interface TrackerItem {
  id: string;
  tone: TrackerTone;
  title: string;
  active?: boolean;
}

export interface CategorySegment {
  key: string;
  label: string;
  value: number;
  pct: number;
  startPct: number;
  endPct: number;
  tone: TrackerTone;
}

export interface BarListRow {
  key: string;
  label: string;
  value: number;
  pctOfMax: number;
  openCount: number;
  criticalCount: number;
  closedCount: number;
  overdueCount: number;
}

const CONTROL_TONE: Record<ControlInstance["control_state"], TrackerTone> = {
  CONFORMANT: "ok",
  OBSERVED: "danger",
  INCOMPLETE: "warn",
  DEFERRED: "warn",
  NOT_APPLICABLE: "neutral",
  PENDING: "neutral",
};

const CONTROL_STATE_TEXT: Record<ControlInstance["control_state"], string> = {
  CONFORMANT: "Conforme",
  OBSERVED: "Con hallazgo",
  INCOMPLETE: "Pendiente",
  DEFERRED: "Postergado",
  NOT_APPLICABLE: "No aplica",
  PENDING: "Sin evaluar",
};

/**
 * Convierte los controles de una sesión activa en bloques discretos estilo Tracker.
 */
export function buildSessionTracker(
  controls: ControlInstance[],
  activeInstanceId?: string | null
): TrackerItem[] {
  return controls.map((ctrl, idx) => ({
    id: ctrl.instance_id,
    tone: CONTROL_TONE[ctrl.control_state] ?? "neutral",
    title: `${idx + 1}. ${ctrl.title} · ${CONTROL_STATE_TEXT[ctrl.control_state] ?? ctrl.control_state}`,
    active: ctrl.instance_id === activeInstanceId,
  }));
}

/**
 * Convierte las tarjetas de unidad del tablero ejecutivo en bloques estilo Tracker.
 */
export function buildUnitTracker(units: DashboardUnitCard[]): TrackerItem[] {
  return units.map((u) => {
    const tone: TrackerTone =
      u.handover_status === "BLOCKED_FOR_HANDOVER"
        ? "danger"
        : u.awaiting_validation > 0 || u.open_observations > 0
          ? "warn"
          : "ok";
    const statusText =
      tone === "danger"
        ? `${u.open_critical} crítico(s) bloqueando entrega`
        : tone === "warn"
          ? `${u.open_observations} observación(es) en curso`
          : "Sin bloqueos";
    return {
      id: u.unit_id,
      tone,
      title: `${u.unit_id} · ${statusText} (${u.completeness_label})`,
    };
  });
}

/**
 * Calcula segmentos proporcionales y límites acumulados (0–100 %) estilo CategoryBar.
 */
export function buildSlaCategorySegments(
  sla: ManagerDashboardData["sla_breakdown"]
): CategorySegment[] {
  const entries: Array<{
    key: string;
    label: string;
    value: number;
    tone: TrackerTone;
  }> = [
    { key: "on_track", label: "En plazo", value: Math.max(0, sla.on_track), tone: "ok" },
    { key: "due_soon", label: "Por vencer", value: Math.max(0, sla.due_soon), tone: "warn" },
    { key: "overdue", label: "Vencidos", value: Math.max(0, sla.overdue), tone: "danger" },
    { key: "no_sla", label: "Sin SLA", value: Math.max(0, sla.no_sla), tone: "neutral" },
  ];
  const total = entries.reduce((acc, item) => acc + item.value, 0);
  if (total <= 0) return [];

  let cursor = 0;
  const out: CategorySegment[] = [];
  for (const entry of entries) {
    if (entry.value <= 0) continue;
    const pct = (entry.value / total) * 100;
    const startPct = cursor;
    const endPct = Math.min(100, cursor + pct);
    cursor = endPct;
    out.push({
      ...entry,
      pct: Math.round(pct),
      startPct,
      endPct,
    });
  }
  return out;
}

/**
 * Ordena las especialidades con hallazgos y calcula el ancho relativo estilo BarList.
 */
export function buildSpecialtyBarRows(
  bySpecialty: DashboardSpecialtyStat[],
  formatLabel: (specialty: string) => string
): BarListRow[] {
  const active = bySpecialty.filter((s) => s.open_count + s.closed_count > 0);
  const sorted = [...active].sort(
    (a, b) =>
      b.open_count - a.open_count ||
      b.critical_count - a.critical_count ||
      b.closed_count - a.closed_count ||
      a.specialty.localeCompare(b.specialty)
  );
  const maxVal = Math.max(
    1,
    ...sorted.map((s) => s.open_count + s.closed_count)
  );
  return sorted.map((s) => {
    const total = s.open_count + s.closed_count;
    return {
      key: s.specialty,
      label: formatLabel(s.specialty),
      value: total,
      pctOfMax: total === 0 ? 0 : Math.max(8, Math.round((total / maxVal) * 100)),
      openCount: s.open_count,
      criticalCount: s.critical_count,
      closedCount: s.closed_count,
      overdueCount: s.overdue_count,
    };
  });
}
