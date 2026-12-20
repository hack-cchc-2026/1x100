import type {
  BarListRow,
  CategorySegment,
  TrackerItem,
  TrackerTone,
} from "../lib/analyticsLayout";

interface ProgressCircleProps {
  value: number | null | undefined;
  size?: number;
  strokeWidth?: number;
  tone?: TrackerTone;
  label?: string;
  ariaLabel?: string;
}

/**
 * Indicador circular SVG minimalista estilo Tremor ProgressCircle sin dependencias externas.
 */
export function ProgressCircle({
  value,
  size = 52,
  strokeWidth = 5,
  tone = "ok",
  label,
  ariaLabel,
}: ProgressCircleProps) {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const clamped =
    typeof value === "number" && Number.isFinite(value)
      ? Math.max(0, Math.min(100, value))
      : 0;
  const offset = circumference - (clamped / 100) * circumference;

  return (
    <div
      className={`ag-progress-circle tone-${tone}`}
      style={{ width: size, height: size }}
      role="img"
      aria-label={ariaLabel ?? `Progreso ${Math.round(clamped)}%`}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <circle
          className="ag-progress-bg"
          cx={size / 2}
          cy={size / 2}
          r={radius}
          strokeWidth={strokeWidth}
        />
        {typeof value === "number" && Number.isFinite(value) && (
          <circle
            className="ag-progress-fg"
            cx={size / 2}
            cy={size / 2}
            r={radius}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            transform={`rotate(-90 ${size / 2} ${size / 2})`}
          />
        )}
      </svg>
      <span className="ag-progress-text">
        {label ?? (typeof value === "number" ? `${Math.round(clamped)}%` : "—")}
      </span>
    </div>
  );
}

interface TrackerStripProps {
  items: TrackerItem[];
  ariaLabel: string;
  onSelect?: (id: string) => void;
  compact?: boolean;
}

/**
 * Tira de bloques discretos estilo Tremor Tracker para estado por control o por unidad.
 */
export function TrackerStrip({
  items,
  ariaLabel,
  onSelect,
  compact = false,
}: TrackerStripProps) {
  if (items.length === 0) return null;
  return (
    <div
      className={`ag-tracker ${compact ? "compact" : ""}`}
      role={onSelect ? "group" : "img"}
      aria-label={ariaLabel}
    >
      {items.map((item) =>
        onSelect ? (
          <button
            key={item.id}
            type="button"
            className={`ag-tracker-block tone-${item.tone} ${item.active ? "is-active" : ""}`}
            title={item.title}
            aria-label={item.title}
            aria-current={item.active ? "step" : undefined}
            onClick={() => onSelect(item.id)}
          />
        ) : (
          <span
            key={item.id}
            className={`ag-tracker-block tone-${item.tone} ${item.active ? "is-active" : ""}`}
            title={item.title}
          />
        )
      )}
    </div>
  );
}

interface CategoryScaleBarProps {
  segments: CategorySegment[];
  ariaLabel: string;
}

/**
 * Barra proporcional segmentada con escala numérica estilo Tremor CategoryBar.
 */
export function CategoryScaleBar({
  segments,
  ariaLabel,
}: CategoryScaleBarProps) {
  if (segments.length === 0) {
    return (
      <div className="ag-category-wrap" aria-label={ariaLabel}>
        <div className="ag-category-track">
          <span className="ag-category-seg tone-neutral" style={{ width: "100%" }} />
        </div>
        <div className="ag-category-legend">
          <span className="muted-text">Sin observaciones registradas en este alcance.</span>
        </div>
      </div>
    );
  }

  return (
    <div className="ag-category-wrap" aria-label={ariaLabel}>
      <div className="ag-category-scale" aria-hidden="true">
        <span>0%</span>
        {segments.slice(0, -1).map((seg) =>
          seg.endPct >= 14 && seg.endPct <= 88 ? (
            <span
              key={`tick-${seg.key}`}
              className="ag-category-tick"
              style={{ left: `${seg.endPct}%` }}
            >
              {Math.round(seg.endPct)}%
            </span>
          ) : null
        )}
        <span>100%</span>
      </div>
      <div className="ag-category-track" role="img" aria-label={ariaLabel}>
        {segments.map((seg) => (
          <span
            key={seg.key}
            className={`ag-category-seg tone-${seg.tone}`}
            style={{ width: `${Math.max(4, seg.endPct - seg.startPct)}%` }}
            title={`${seg.label}: ${seg.value} (${seg.pct}%)`}
          />
        ))}
      </div>
      <div className="ag-category-legend">
        {segments.map((seg) => (
          <span key={`leg-${seg.key}`} className="ag-legend-item">
            <i className={`ag-dot tone-${seg.tone}`} aria-hidden="true" />
            <span>{seg.label}</span>
            <strong>{seg.value}</strong>
          </span>
        ))}
      </div>
    </div>
  );
}

interface BarListInteractiveProps {
  rows: BarListRow[];
  activeKey?: string | null;
  onSelectRow?: (key: string) => void;
}

/**
 * Lista proporcional de barras horizontales interactivas estilo Tremor BarList.
 */
export function BarListInteractive({
  rows,
  activeKey,
  onSelectRow,
}: BarListInteractiveProps) {
  if (rows.length === 0) return null;

  return (
    <div className="ag-bar-list">
      {rows.map((row) => {
        const hasRisk = row.criticalCount > 0 || row.overdueCount > 0;
        const isActive = activeKey === row.key;
        const Tag = onSelectRow ? "button" : "div";

        return (
          <Tag
            key={row.key}
            {...(onSelectRow
              ? {
                  type: "button" as const,
                  "aria-pressed": isActive,
                  onClick: () => onSelectRow(row.key),
                }
              : {})}
            className={`ag-bar-row ${onSelectRow ? "is-interactive" : ""} ${
              isActive ? "is-active" : ""
            }`}
          >
            <div className="ag-bar-track">
              <span
                className={`ag-bar-fill ${hasRisk ? "tone-danger" : row.openCount > 0 ? "tone-warn" : "tone-ok"}`}
                style={{ width: `${row.pctOfMax}%` }}
                aria-hidden="true"
              />
              <span className="ag-bar-label">{row.label}</span>
            </div>
            <span className="ag-bar-metrics">
              <strong>{row.openCount}</strong> ab. · {row.closedCount} cerr.
              {row.overdueCount > 0 && (
                <span className="text-danger-strong"> · {row.overdueCount} SLA</span>
              )}
            </span>
          </Tag>
        );
      })}
    </div>
  );
}
