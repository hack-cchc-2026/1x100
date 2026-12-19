import { useState } from "react";
import { CalendarClock, Coins, Lightbulb, Loader2, Users } from "lucide-react";
import type {
  RemediationDecision,
  RemediationLine,
  RemediationProposal,
} from "../types";

interface RemediationPanelProps {
  observationId: string;
  online: boolean;
  actorName: string;
  existingDecision?: RemediationDecision | null;
}

const clp = new Intl.NumberFormat("es-CL", {
  style: "currency",
  currency: "CLP",
  maximumFractionDigits: 0,
});

function formatWhen(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("es-CL", {
    weekday: "short",
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    // Las obras están en Chile: mostrar siempre la hora local de la obra.
    timeZone: "America/Santiago",
  });
}

function slaLabel(ok: boolean | null | undefined): string {
  if (ok === true) return "Entra en plazo contractual";
  if (ok === false) return "Excede plazo contractual";
  return "Sin plazo contractual";
}

function slaBadge(ok: boolean | null | undefined): string {
  if (ok === true) return "ok";
  if (ok === false) return "danger";
  return "neutral";
}

function ResourceList({ title, lines }: { title: string; lines: RemediationLine[] }) {
  if (!lines.length) return null;
  return (
    <div className="remedy-block">
      <strong>{title}</strong>
      <ul>
        {lines.map((l) => (
          <li key={`${l.tipo}-${l.descripcion}`}>
            {l.descripcion} · {l.cantidad} {l.unidad}
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * Agente de soluciones: propone 2-3 opciones para un hallazgo, la persona elige
 * una y el agente desarrolla recursos, presupuesto y programación de plazos.
 * Cifras = estimados de referencia con datos de ejemplo.
 */
export function RemediationPanel({
  observationId,
  online,
  actorName,
  existingDecision,
}: RemediationPanelProps) {
  const [proposal, setProposal] = useState<RemediationProposal | null>(null);
  const [selected, setSelected] = useState<string>("");
  const [rationale, setRationale] = useState("");
  const [decision, setDecision] = useState<RemediationDecision | null>(
    existingDecision ?? null
  );
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState("");

  async function loadOptions() {
    setLoading(true);
    setStatus("Buscando soluciones para este hallazgo…");
    try {
      const r = await fetch(
        `/api/v1/observations/${observationId}/remediation/options`
      );
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const body = await r.json();
      const p = body.proposal as RemediationProposal;
      setProposal(p);
      setSelected(p.recomendacion_id);
      setStatus(`${p.opciones.length} soluciones propuestas. Elige una para planificar.`);
    } catch {
      setStatus("No se pudieron cargar las soluciones. Revisa la conexión e intenta de nuevo.");
    } finally {
      setLoading(false);
    }
  }

  async function choose() {
    if (!selected) return;
    setLoading(true);
    setStatus("Armando el plan de la solución elegida…");
    try {
      const r = await fetch(
        `/api/v1/observations/${observationId}/remediation/plan`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-Actor-Role": "SITE_MANAGER",
          },
          body: JSON.stringify({
            option_id: selected,
            actor_id: actorName,
            actor_role: "SITE_MANAGER",
            rationale: rationale.trim(),
          }),
        }
      );
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const body = await r.json();
      setDecision(body.decision as RemediationDecision);
      setProposal(null);
      setStatus("Plan listo: recursos, presupuesto y plazos estimados.");
    } catch {
      setStatus("No se pudo registrar la elección. Intenta de nuevo.");
    } finally {
      setLoading(false);
    }
  }

  const plan = decision?.plan;

  return (
    <section className="remedy" aria-label="Agente de soluciones">
      <p className="sr-only" aria-live="polite">
        {status}
      </p>

      {loading && (
        <div className="copilot-thinking" role="status" aria-live="polite">
          <div className="copilot-thinking-head">
            <Loader2 size={16} className="spin" aria-hidden="true" />
            <span>{status || "Águila analizando soluciones..."}</span>
          </div>
        </div>
      )}

      {!proposal && !plan && (
        <button
          type="button"
          className="btn btn-manager btn-block"
          onClick={loadOptions}
          disabled={!online || loading}
        >
          <Lightbulb size={18} />
          {online ? "Proponer soluciones" : "Proponer soluciones (requiere conexión)"}
        </button>
      )}

      {proposal && (
        <fieldset className="remedy-options">
          <legend>
            <strong>Soluciones propuestas</strong> · {proposal.hallazgo_tipo}
          </legend>
          <p className="muted-text">{proposal.aviso}</p>
          {proposal.plazo_contractual_vence && (
            <p className="muted-text">
              Plazo contractual vence: {formatWhen(proposal.plazo_contractual_vence)}
            </p>
          )}
          {proposal.opciones.map((o) => (
            <label
              key={o.option_id}
              className={`remedy-option ${selected === o.option_id ? "is-selected" : ""}`}
            >
              <input
                type="radio"
                name={`remedy-${observationId}`}
                value={o.option_id}
                checked={selected === o.option_id}
                onChange={() => setSelected(o.option_id)}
              />
              <span className="remedy-option-body">
                <span className="row-gap">
                  <strong>{o.titulo}</strong>
                  {o.recomendada && <span className="badge info">Recomendada</span>}
                </span>
                <span>{o.descripcion}</span>
                <span className="muted-text">{o.justificacion}</span>
                <span className="row-gap">
                  <span className="badge neutral">
                    {clp.format(o.resumen.costo_total_clp)} estimado
                  </span>
                  <span className="badge neutral">
                    {o.resumen.duracion_horas_trabajo} h de trabajo
                  </span>
                  <span className={`badge ${slaBadge(o.resumen.cumple_plazo_contractual)}`}>
                    {slaLabel(o.resumen.cumple_plazo_contractual)}
                  </span>
                </span>
                {o.riesgos.length > 0 && (
                  <span className="muted-text">Riesgo: {o.riesgos.join(" ")}</span>
                )}
              </span>
            </label>
          ))}
          <label htmlFor={`remedy-note-${observationId}`}>
            Motivo de la elección (opcional)
          </label>
          <input
            id={`remedy-note-${observationId}`}
            className="remedy-input"
            value={rationale}
            onChange={(e) => setRationale(e.target.value)}
            placeholder="Ej.: hay piezas del mismo lote en bodega"
          />
          <button
            type="button"
            className="btn btn-manager btn-block"
            onClick={choose}
            disabled={!online || loading || !selected}
          >
            Elegir esta solución y planificar
          </button>
          <p className="muted-text">
            El agente propone; la decisión es tuya. Elegir no cierra el hallazgo.
          </p>
        </fieldset>
      )}

      {plan && decision && (
        <div className="remedy-plan">
          <div className="row-between">
            <strong>Plan: {plan.titulo}</strong>
            <span className={`badge ${slaBadge(plan.programacion.cumple_plazo_contractual)}`}>
              {slaLabel(plan.programacion.cumple_plazo_contractual)}
            </span>
          </div>
          <p>{plan.resumen}</p>
          <p className="muted-text">
            Elegido por {decision.chosen_by} · {formatWhen(decision.chosen_at)}
            {decision.rationale ? ` · ${decision.rationale}` : ""}
          </p>
          {plan.programacion.alerta && (
            <div className="banner warn" role="status">
              {plan.programacion.alerta}
            </div>
          )}

          <h3>
            <Users size={16} aria-hidden="true" /> Recursos
          </h3>
          <ResourceList title="Humanos" lines={plan.recursos.humanos} />
          <ResourceList title="Técnicos (materiales y equipos)" lines={plan.recursos.tecnicos} />
          <ResourceList title="Infraestructura y logística" lines={plan.recursos.infraestructura} />

          <h3>
            <Coins size={16} aria-hidden="true" /> Presupuesto estimado
          </h3>
          <table className="remedy-table">
            <tbody>
              <tr>
                <td>Costo directo</td>
                <td>{clp.format(plan.presupuesto.costo_directo_clp)}</td>
              </tr>
              <tr>
                <td>Gastos generales ({plan.presupuesto.gastos_generales_pct}%)</td>
                <td>{clp.format(plan.presupuesto.gastos_generales_clp)}</td>
              </tr>
              <tr>
                <td>Contingencia ({plan.presupuesto.contingencia_pct}%)</td>
                <td>{clp.format(plan.presupuesto.contingencia_clp)}</td>
              </tr>
              <tr>
                <th scope="row">Total estimado</th>
                <th>{clp.format(plan.presupuesto.total_clp)}</th>
              </tr>
            </tbody>
          </table>
          <p className="muted-text">{plan.presupuesto.cargo_sugerido}</p>

          <h3>
            <CalendarClock size={16} aria-hidden="true" /> Programación
          </h3>
          <ol className="remedy-schedule">
            {plan.programacion.tareas.map((t) => (
              <li key={t.tarea_id}>
                <strong>{t.nombre}</strong>
                <span className="muted-text">
                  {t.tipo === "ESPERA" ? "Espera" : t.recurso} · {formatWhen(t.inicio)} →{" "}
                  {formatWhen(t.termino)}
                </span>
              </li>
            ))}
          </ol>
          {plan.programacion.plazo_contractual_vence && (
            <p className="muted-text">
              Término estimado {formatWhen(plan.programacion.termino)} · plazo contractual{" "}
              {formatWhen(plan.programacion.plazo_contractual_vence)}
            </p>
          )}
          <p className="muted-text">{plan.aviso}</p>
          <button
            type="button"
            className="btn btn-ghost btn-block"
            onClick={() => {
              setDecision(null);
              loadOptions();
            }}
            disabled={!online || loading}
          >
            Cambiar solución
          </button>
        </div>
      )}
    </section>
  );
}
