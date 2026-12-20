"""Síntesis determinista de la visita y propuesta a petición del encargado."""
from html import escape


def compact(value, limit):
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def summary(report, blocked):
    items = sorted(
        (f for f in report.findings if f.get("review_status") != "CLOSED_BY_HUMAN"),
        key=lambda f: (f.get("severity") != "CRITICAL", not f.get("evidence_pending")),
    )
    m = report.metrics
    lines = [
        f"<b>{escape(compact(report.unit_id, 50))} · v{report.version_no}</b> · "
        + escape(compact(report.inspector_id, 60)),
        f"{len(items)} abiertos · {m.pending_p} controles pendientes",
    ]
    for f in items[:3]:
        room = compact(f.get("room_label") or f.get("room_code") or "Recinto", 35)
        note = compact(f.get("inspector_text") or f.get("step_code"), 110)
        severity = "Crítico" if f.get("severity") == "CRITICAL" else "Alto"
        evidence = " (falta evidencia)" if f.get("evidence_pending") else ""
        lines.append(f"• <b>{severity} · {escape(room)}</b> — {escape(note)}{evidence}")
    if len(items) > 3:
        lines.append(f"Otros {len(items)-3} en el adjunto.")
    actions = []
    if blocked or any(f.get("severity") == "CRITICAL" for f in items):
        actions.append("Resolver los bloqueos antes de entregar la unidad.")
    elif items or m.observed_o:
        actions.append("Revisar los hallazgos con el encargado.")
    if m.pending_p or not m.applicable_a or report.report_state != "COMPLETE":
        actions.append("Completar la inspección.")
    if not actions:
        actions.append("Sin pendientes registrados. El encargado valida la entrega.")
    lines.append("<b>Conclusión</b> · " + " ".join(actions))
    if items:
        lines.append("Para solicitar alternativas, abre Informes en Águila y elige el hallazgo.")
    return "\n".join(lines)


def proposal_document(report, finding, proposal):
    """Devuelve una leyenda plana y un adjunto HTML con valores del agente de soluciones."""
    p = proposal
    if p["observation_id"] != finding["observation_id"]:
        raise ValueError("La propuesta corresponde a otro hallazgo")
    best = next(o for o in p["opciones"] if o["option_id"] == p["recomendacion_id"])
    ctx = p.get("contexto_obra") or {}
    room = finding.get("room_label") or finding.get("room_code") or "Recinto"
    title = f"Águila · {compact(report.unit_id, 50)} · {compact(room, 45)} · v{report.version_no}"

    def cost(option):
        return "$" + format(option["resumen"]["costo_total_clp"], ",").replace(",", ".") + " CLP"

    caption = "\n".join([
        title, "Simulación" if ctx.get("obra_ficticia") else "Propuesta de corrección",
        compact(p["hallazgo_tipo"], 80), "Sugerencia · " + compact(best["titulo"], 100),
        f"{cost(best)} estimados · Fin {best['resumen']['termino_estimado']}",
        compact(p["motivo_recomendacion"], 200), "Requiere decisión humana en Águila.",
    ])
    parts = ['<!doctype html><html lang="es"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width,initial-scale=1">',
             '<title>Águila · Propuesta</title><style>body{font:1rem/1.55 system-ui;color:#153247;'
             'max-width:46rem;margin:auto;padding:1rem;overflow-wrap:anywhere}h2{border-top:'
             '3px solid #127369;padding-top:1rem}</style><main>']

    def add(tag, value):
        if value:
            parts.append(f"<{tag}>{escape(str(value))}</{tag}>")

    add("h1", title)
    add("p", f"{report.report_id} · {p['observation_id']}")
    add("p", finding.get("inspector_text") or p["hallazgo_tipo"])
    if ctx.get("obra_ficticia"):
        add("strong", "Simulación con datos de ejemplo")
    add("p", p["aviso"])
    add("p", "Vencimiento contractual · " + (p.get("plazo_contractual_vence") or "sin confirmar"))
    add("p", ctx.get("aviso"))
    add("p", ctx.get("impacto"))
    add("strong", "Recomendación · " + best["titulo"])
    add("p", p["motivo_recomendacion"])
    for o in p["opciones"]:
        s = o["resumen"]
        add("h2", o["titulo"])
        add("p", o["descripcion"])
        add("p", o["cuando_conviene"])
        add("strong", f"{cost(o)} · {s['duracion_horas_trabajo']} h · Fin {s['termino_estimado']}")
        add("p", {True: "Dentro de plazo", False: "Excede plazo", None: "Plazo sin confirmar"}[
            s["cumple_plazo_contractual"]])
        add("p", o["justificacion"])
        for risk in o["riesgos"]:
            add("p", "Riesgo · " + risk)
        for impact in ctx.get("impactos", []):
            if impact["option_id"] == o["option_id"]:
                add("p", impact["texto"])
    add("strong", "El encargado debe elegir en Águila. El hallazgo sigue abierto.")
    return caption, "".join(parts + ["</main></html>"]).encode()
