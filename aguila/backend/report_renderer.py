"""Renderizador ejecutivo minimalista para Dashboard, HTML imprimible y Telegram."""

from __future__ import annotations

import base64
import html
import io
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PIL import Image, ImageDraw, ImageFont

from aguila.domain.evidence import EvidenceVault
from aguila.domain.models import (
    ContractsConfig,
    ControlInstance,
    InspectionProtocolsConfig,
    InspectionReportVersion,
    ObservationRecord,
    UnitHandoverStatus,
)

EVIDENCE_JPG_RE = re.compile(r"^/api/v1/evidence/([A-Za-z0-9_-]{4,100})\.jpg$")

STATE_LABELS = {
    "CONFORMANT": "Conforme",
    "OBSERVED": "Con hallazgo",
    "PENDING": "Pendiente",
    "INCOMPLETE": "Falta evidencia",
    "DEFERRED": "Postergado",
    "NOT_APPLICABLE": "No aplica",
}

REVIEW_LABELS = {
    "PENDING_REVIEW": "Pendiente revisión",
    "UNDER_REMEDIATION": "En reparación",
    "CLOSURE_EVIDENCE_ATTACHED": "Cierre por validar",
    "CLOSED_BY_HUMAN": "Cerrado verificado",
    "REOPENED": "Reabierto",
}

ACOUSTIC_LABELS = {
    "HOLLOW_SUSPECTED": "Sonido hueco (ref.)",
    "SOLID_LIKELY": "Sonido firme (ref.)",
    "INCONCLUSIVE_NOISE": "Audio no concluyente",
}

LOCAL_COMP_LABELS = {
    "SIMILAR": "Sonido similar a referencia",
    "DIFFERENT": "Sonido distinto, revisar",
    "NO_REFERENCE": "Audio sin referencia",
}


@dataclass(frozen=True)
class RenderedReportBundle:
    """Paquete completo listo para vista web, descarga HTML y despacho Telegram."""

    report_id: str
    card_png: bytes
    short_caption_html: str
    summary_html: str
    html_filename: str
    html_bytes: bytes
    photo_attachments: list[tuple[str, bytes, str]]


def _santiago_tz():
    try:
        return ZoneInfo("America/Santiago")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=-3))


def format_clt_datetime(iso_ts: str) -> str:
    """Formatea timestamp ISO en hora de Chile legible."""
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        local_dt = dt.astimezone(_santiago_tz())
        months = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
        return f"{local_dt.day:02d} {months[local_dt.month - 1]} {local_dt.year} · {local_dt.strftime('%H:%M')} CLT"
    except ValueError:
        return iso_ts


def _truncate(text: str, max_len: int) -> str:
    clean = " ".join(text.split())
    if len(clean) <= max_len:
        return clean
    return clean[: max(0, max_len - 1)].rstrip() + "…"


def _load_evidence_jpeg(vault: EvidenceVault | None, url: str | None) -> bytes | None:
    if vault is None or not url:
        return None
    match = EVIDENCE_JPG_RE.match(url.strip())
    if not match:
        return None
    try:
        target = vault.resolve_safe_path(match.group(1), ext="jpg")
        return target.read_bytes() if target.exists() else None
    except ValueError:
        return None


def _room_name(room_code: str, room_label: str | None, protocols: InspectionProtocolsConfig | None) -> str:
    if room_label:
        return room_label
    if protocols and room_code in protocols.rooms:
        return protocols.rooms[room_code].room_name
    return room_code.replace("_", " ").title()


def _step_title(step_code: str, room_code: str, protocols: InspectionProtocolsConfig | None) -> str:
    if protocols and room_code in protocols.rooms:
        for step in protocols.rooms[room_code].steps:
            if step.step_code == step_code:
                return step.title
    return step_code.replace("_", " ").title()


def _load_font(size: int, bold: bool = False) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    candidates = (
        [
            "C:/Windows/Fonts/segoeuib.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
        if bold
        else [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    bg: str,
    fg: str,
    font: ImageFont.ImageFont | ImageFont.FreeTypeFont,
    border: str | None = None,
) -> int:
    x, y = xy
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    pad_x, pad_y = 14, 7
    w = tw + pad_x * 2
    h = th + pad_y * 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=bg, outline=border, width=1 if border else 0)
    draw.text((x + pad_x, y + pad_y - bbox[1]), text, fill=fg, font=font)
    return w


def render_report_card_png(
    *,
    report: InspectionReportVersion,
    site_name: str,
    protocols: InspectionProtocolsConfig | None,
    observations: list[ObservationRecord],
    handover_status: UnitHandoverStatus,
) -> bytes:
    """Genera tarjeta visual minimalista tipo dashboard ejecutivo (1200x780 PNG)."""
    w, h = 1200, 780
    img = Image.new("RGB", (w, h), "#F3F1EB")
    draw = ImageDraw.Draw(img)

    f_eyebrow = _load_font(15, bold=True)
    f_label = _load_font(14, bold=True)
    f_body = _load_font(18, bold=False)
    f_body_bold = _load_font(18, bold=True)
    f_unit = _load_font(44, bold=True)
    f_kpi = _load_font(38, bold=True)
    f_small = _load_font(15, bold=False)
    f_pill = _load_font(14, bold=True)

    # Tarjeta principal blanca con borde fino de precisión
    card_x0, card_y0, card_x1, card_y1 = 28, 24, w - 28, h - 24
    draw.rounded_rectangle(
        [card_x0, card_y0, card_x1, card_y1],
        radius=20,
        fill="#FFFFFF",
        outline="#D5D0C5",
        width=2,
    )
    # Barra superior sutil de identidad pizarra
    draw.rounded_rectangle([card_x0, card_y0, card_x1, card_y0 + 10], radius=6, fill="#1C262E")

    pad_x = card_x0 + 38
    right_x = card_x1 - 38

    # Fila 1: Marca técnica + estado versión
    draw.text((pad_x, card_y0 + 30), "ÁGUILA · REPORTE EJECUTIVO DE INSPECCIÓN", fill="#4B5563", font=f_eyebrow)
    ver_label = f"INFORME v{report.version_no} · {'COMPLETO' if report.report_state == 'COMPLETE' else 'PARCIAL'}"
    ver_bg = "#DCFCE7" if report.report_state == "COMPLETE" else "#FEF3C7"
    ver_fg = "#15803D" if report.report_state == "COMPLETE" else "#A16207"
    ver_w = draw.textbbox((0, 0), ver_label, font=f_pill)[2] + 28
    _draw_pill(draw, (right_x - ver_w, card_y0 + 24), ver_label, ver_bg, ver_fg, f_pill)

    # Fila 2: Obra + Unidad + Semáforo entrega
    draw.text((pad_x, card_y0 + 68), _truncate(site_name, 70), fill="#4B5563", font=f_body)
    draw.text((pad_x, card_y0 + 92), report.unit_id, fill="#11181E", font=f_unit)

    is_blocked = handover_status == "BLOCKED_FOR_HANDOVER"
    status_text = "BLOQUEADA PARA ENTREGA" if is_blocked else "SIN BLOQUEOS CRÍTICOS"
    status_bg = "#FEE2E2" if is_blocked else "#DCFCE7"
    status_fg = "#B91C1C" if is_blocked else "#15803D"
    status_border = "#FCA5A5" if is_blocked else "#86EFAC"
    st_w = draw.textbbox((0, 0), status_text, font=f_pill)[2] + 28
    _draw_pill(draw, (right_x - st_w, card_y0 + 102), status_text, status_bg, status_fg, f_pill, border=status_border)

    # Línea divisoria
    draw.line([pad_x, card_y0 + 162, right_x, card_y0 + 162], fill="#E5E1D8", width=1)

    # Fila 3: Trazabilidad del inspector que revisó (3 columnas)
    meta_y = card_y0 + 180
    col_w = (right_x - pad_x) // 3
    scope_desc = (
        f"{_truncate(report.plan.filename, 24)} · Rev. {report.plan.revision}"
        if report.plan
        else f"{len(report.room_codes)} recinto(s) · Proto v{report.protocol_version}"
    )
    meta_cols = [
        ("INSPECTOR QUE REVISÓ", _truncate(report.inspector_id, 28)),
        ("EMISIÓN DEL INFORME", format_clt_datetime(report.created_at)),
        ("ALCANCE AUDITADO", scope_desc),
    ]
    for idx, (lbl, val) in enumerate(meta_cols):
        cx = pad_x + idx * col_w
        draw.text((cx, meta_y), lbl, fill="#6B7280", font=f_label)
        draw.text((cx, meta_y + 22), val, fill="#11181E", font=f_body_bold)

    # Fila 4: 3 KPIs minimalistas con barra de progreso
    kpi_y0 = card_y0 + 250
    kpi_h = 132
    gap = 18
    box_w = ((right_x - pad_x) - 2 * gap) // 3
    m = report.metrics
    crit_open = sum(1 for o in observations if o.severity == "CRITICAL" and o.status != "VERIFIED_CLOSED")

    kpis = [
        (
            "COMPLETITUD DE VISITA",
            m.completeness_label,
            f"{m.evaluated_e} de {m.applicable_a} controles evaluados",
            (m.completeness_pct or 0.0) / 100.0,
            "#1C262E",
        ),
        (
            "CUMPLIMIENTO CChC",
            m.compliance_label,
            f"{m.conformant_c} conformes · {m.not_applicable_na} no aplica",
            (m.compliance_pct or 0.0) / 100.0,
            "#15803D" if (m.compliance_pct or 0.0) >= 85.0 else "#B45309",
        ),
        (
            "HALLAZGOS Y PENDIENTES",
            f"{m.observed_o} obs.",
            f"{crit_open} críticos abiertos · {m.pending_p} pendientes",
            min(1.0, (m.observed_o / max(1, m.applicable_a))),
            "#B91C1C" if crit_open > 0 else ("#B45309" if m.observed_o > 0 else "#15803D"),
        ),
    ]
    for idx, (title, val, sub, ratio, bar_color) in enumerate(kpis):
        bx0 = pad_x + idx * (box_w + gap)
        bx1 = bx0 + box_w
        draw.rounded_rectangle([bx0, kpi_y0, bx1, kpi_y0 + kpi_h], radius=14, fill="#F8F7F4", outline="#E5E1D8", width=1)
        draw.text((bx0 + 18, kpi_y0 + 14), title, fill="#6B7280", font=f_label)
        draw.text((bx0 + 18, kpi_y0 + 38), val, fill="#11181E", font=f_kpi)
        draw.text((bx0 + 18, kpi_y0 + 86), sub, fill="#4B5563", font=f_small)
        bar_y = kpi_y0 + 114
        bar_w = box_w - 36
        draw.rounded_rectangle([bx0 + 18, bar_y, bx0 + 18 + bar_w, bar_y + 6], radius=3, fill="#E5E1D8")
        fill_w = max(6 if ratio > 0 else 0, int(bar_w * max(0.0, min(1.0, ratio))))
        if fill_w > 0:
            draw.rounded_rectangle([bx0 + 18, bar_y, bx0 + 18 + fill_w, bar_y + 6], radius=3, fill=bar_color)

    # Fila 5: Hallazgos principales (máximo 3 filas limpias)
    list_y = kpi_y0 + kpi_h + 26
    draw.text((pad_x, list_y), f"DETALLE DE HALLAZGOS ({len(observations)})", fill="#4B5563", font=f_label)
    row_y = list_y + 28
    if not observations:
        draw.rounded_rectangle([pad_x, row_y, right_x, row_y + 76], radius=12, fill="#F0FDF4", outline="#BBF7D0", width=1)
        draw.text((pad_x + 20, row_y + 25), "Sin hallazgos observados en los controles evaluados de esta visita.", fill="#166534", font=f_body_bold)
    else:
        ordered = sorted(observations, key=lambda o: (o.severity != "CRITICAL", o.created_at))[:3]
        for idx, obs in enumerate(ordered):
            ry0 = row_y + idx * 74
            ry1 = ry0 + 64
            draw.rounded_rectangle([pad_x, ry0, right_x, ry1], radius=10, fill="#FFFFFF", outline="#E5E1D8", width=1)
            dot_col = "#B91C1C" if obs.severity == "CRITICAL" else "#B45309"
            draw.ellipse([pad_x + 14, ry0 + 25, pad_x + 26, ry0 + 37], fill=dot_col)
            r_name = _room_name(obs.room_code, obs.room_label, protocols)
            s_title = _step_title(obs.step_code, obs.room_code, protocols)
            head_txt = _truncate(f"{r_name} · {s_title}", 58)
            note_txt = _truncate(obs.inspector_note or obs.summary, 74)
            draw.text((pad_x + 38, ry0 + 10), head_txt, fill="#11181E", font=f_body_bold)
            draw.text((pad_x + 38, ry0 + 35), note_txt, fill="#4B5563", font=f_small)
            tag = (
                f"{obs.contract_code} · SLA {obs.sla_hours}h"
                if obs.contract_match_verified and obs.contract_code
                else ("CRÍTICO" if obs.severity == "CRITICAL" else "ALTO")
            )
            tag_bg = "#FEE2E2" if obs.severity == "CRITICAL" else "#FEF3C7"
            tag_fg = "#B91C1C" if obs.severity == "CRITICAL" else "#A16207"
            tag_w = draw.textbbox((0, 0), tag, font=f_pill)[2] + 28
            _draw_pill(draw, (right_x - tag_w - 12, ry0 + 17), tag, tag_bg, tag_fg, f_pill)
        if len(observations) > 3:
            draw.text(
                (pad_x, row_y + 3 * 74 - 2),
                f"+ {len(observations) - 3} hallazgo(s) adicional(es) en el informe HTML adjunto.",
                fill="#6B7280",
                font=f_small,
            )

    # Footer: Limitación de alcance + validación humana
    footer_y = card_y1 - 46
    draw.line([pad_x, footer_y - 10, right_x, footer_y - 10], fill="#E5E1D8", width=1)
    draw.text((pad_x, footer_y), _truncate(report.scope_limitation_note, 96), fill="#6B7280", font=f_small)
    sign_txt = "Cierre exclusivo por Encargado de Obra"
    sign_w = draw.textbbox((0, 0), sign_txt, font=f_small)[2]
    draw.text((right_x - sign_w, footer_y), sign_txt, fill="#24473B", font=f_small)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_telegram_messages(
    *,
    report: InspectionReportVersion,
    site_name: str,
    protocols: InspectionProtocolsConfig | None,
    observations: list[ObservationRecord],
    handover_status: UnitHandoverStatus,
) -> tuple[str, str]:
    """Construye caption corto (<1024) para la tarjeta PNG y resumen técnico HTML (<4096)."""
    esc = html.escape
    state_txt = "COMPLETO" if report.report_state == "COMPLETE" else "PARCIAL"
    handover_txt = (
        "BLOQUEADA PARA ENTREGA"
        if handover_status == "BLOCKED_FOR_HANDOVER"
        else "SIN BLOQUEOS CRÍTICOS"
    )
    clt_str = format_clt_datetime(report.created_at)
    m = report.metrics

    caption = (
        f"<b>ÁGUILA · INFORME {esc(state_txt)} (v{report.version_no})</b>\n"
        f"<b>{esc(report.unit_id)}</b> · {esc(site_name)}\n"
        f"Estado: <b>{esc(handover_txt)}</b>\n"
        f"Inspector: <b>{esc(report.inspector_id)}</b> · {esc(clt_str)}\n"
        f"Completitud: <b>{esc(m.completeness_label)}</b> ({m.evaluated_e}/{m.applicable_a}) · "
        f"Cumplimiento: <b>{esc(m.compliance_label)}</b> ({m.conformant_c}/{m.evaluated_e})\n"
        f"Hallazgos: <b>{m.observed_o}</b> · Pendientes: <b>{m.pending_p}</b>"
    )
    if len(caption) > 1000:
        caption = caption[:997] + "…"

    lines: list[str] = [
        f"<b>FICHA TÉCNICA DE VISITA · {esc(report.unit_id)}</b>",
        f"Obra: {esc(site_name)} (<code>{esc(report.site_id)}</code>)",
        f"Inspector que revisó: <b>{esc(report.inspector_id)}</b>",
        f"Emisión: {esc(clt_str)} · Protocolo <code>v{esc(report.protocol_version)}</code>",
    ]
    if report.recipient_name:
        lines.append(f"Destinatario asignado: {esc(report.recipient_name)}")
    if report.plan:
        lines.append(
            f"Plano: <code>{esc(report.plan.filename)}</code> (Rev. {esc(report.plan.revision)}) · "
            f"SHA-256 <code>{esc(report.plan.sha256[:12])}…</code>"
        )
    lines.append("")
    lines.append(
        f"<b>Métricas:</b> Aplicables <b>{m.applicable_a}</b> · Conformes <b>{m.conformant_c}</b> · "
        f"Hallazgos <b>{m.observed_o}</b> · Pendientes <b>{m.pending_p}</b> · No aplica <b>{m.not_applicable_na}</b>"
    )

    if observations:
        lines.append("")
        lines.append(f"<b>Hallazgos registrados ({len(observations)}):</b>")
        for idx, obs in enumerate(observations[:8], start=1):
            sev = "CRÍTICO" if obs.severity == "CRITICAL" else "ALTO"
            r_name = _room_name(obs.room_code, obs.room_label, protocols)
            s_title = _step_title(obs.step_code, obs.room_code, protocols)
            note = _truncate(obs.inspector_note or obs.summary, 180)
            contract_part = (
                f" · {obs.contract_code} ({obs.clause_ref}, SLA {obs.sla_hours}h)"
                if obs.contract_match_verified and obs.contract_code
                else ""
            )
            acoustic_part = ""
            if obs.local_comparison:
                acoustic_part = f" · Audio: {LOCAL_COMP_LABELS.get(obs.local_comparison, obs.local_comparison)}"
            elif obs.acoustic_classification:
                acoustic_part = f" · Audio: {ACOUSTIC_LABELS.get(obs.acoustic_classification, obs.acoustic_classification)}"
            lines.append(
                f"{idx}. <b>[{esc(sev)}] {esc(r_name)} — {esc(s_title)}</b>\n"
                f"   Nota: {esc(note)}{esc(acoustic_part)}{esc(contract_part)}"
            )
        if len(observations) > 8:
            lines.append(f"… y {len(observations) - 8} hallazgo(s) más en el documento adjunto.")

    if report.omitted_controls:
        lines.append("")
        lines.append(f"<b>Controles pendientes/postergados ({len(report.omitted_controls)}):</b>")
        for om in report.omitted_controls[:5]:
            lines.append(
                f"• {esc(str(om.get('title', om.get('step_code', ''))))}: {esc(_truncate(str(om.get('reason', '')), 110))}"
            )

    lines.append("")
    lines.append(f"<i>{esc(report.scope_limitation_note)}</i>")
    lines.append("<i>Nota: Ninguna foto ni IA cierra hallazgos; la validación final corresponde al Encargado de Obra.</i>")

    full_html = "\n".join(lines)
    if len(full_html) > 4000:
        full_html = full_html[:3960].rsplit("\n", 1)[0] + "\n\n<i>Detalle completo en el informe adjunto.</i>"
    return caption, full_html


def render_executive_html_report(
    *,
    report: InspectionReportVersion,
    site_name: str,
    protocols: InspectionProtocolsConfig | None,
    contracts: ContractsConfig | None,
    controls: list[ControlInstance],
    observations: list[ObservationRecord],
    handover_status: UnitHandoverStatus,
    vault: EvidenceVault | None = None,
) -> bytes:
    """Genera informe HTML autocontenido minimalista (imprimible a PDF A4/Carta)."""
    esc = html.escape
    del contracts  # El cruce contractual verificado ya viene en ObservationRecord.
    clt_str = format_clt_datetime(report.created_at)
    m = report.metrics
    is_blocked = handover_status == "BLOCKED_FOR_HANDOVER"
    state_badge = "Informe completo" if report.report_state == "COMPLETE" else "Informe parcial"

    def _img_data_uri(url: str | None) -> str | None:
        raw = _load_evidence_jpeg(vault, url)
        if not raw:
            return None
        b64 = base64.b64encode(raw).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"

    control_rows: list[str] = []
    for ctrl in sorted(controls, key=lambda c: (c.room_index, c.room_code, c.step_order, c.step_code)):
        r_name = _room_name(ctrl.room_code, ctrl.room_label, protocols)
        st_label = STATE_LABELS.get(ctrl.control_state, ctrl.control_state)
        st_cls = {
            "CONFORMANT": "pill-ok",
            "OBSERVED": "pill-danger",
            "INCOMPLETE": "pill-warn",
            "DEFERRED": "pill-warn",
        }.get(ctrl.control_state, "pill-neutral")
        ev_text = ", ".join(ctrl.provided_evidence) if ctrl.provided_evidence else "—"
        detail_note = ctrl.na_reason or ctrl.deferred_reason or ""
        control_rows.append(
            "<tr>"
            f"<td><div class='cell-main'>{esc(r_name)}</div><div class='cell-sub'>{esc(ctrl.step_code)}</div></td>"
            f"<td><div class='cell-main'>{esc(ctrl.title)}</div>"
            + (f"<div class='cell-sub'>{esc(detail_note)}</div>" if detail_note else "")
            + "</td>"
            f"<td><span class='pill {st_cls}'>{esc(st_label)}</span></td>"
            f"<td class='mono'>{esc(ev_text)}</td>"
            "</tr>"
        )

    finding_cards: list[str] = []
    for obs in observations:
        r_name = _room_name(obs.room_code, obs.room_label, protocols)
        s_title = _step_title(obs.step_code, obs.room_code, protocols)
        sev_cls = "pill-danger" if obs.severity == "CRITICAL" else "pill-warn"
        sev_lbl = "Crítico" if obs.severity == "CRITICAL" else "Alto"
        rev_lbl = REVIEW_LABELS.get(obs.review_status, obs.review_status)
        before_uri = _img_data_uri(obs.evidence_before_url)
        after_uri = _img_data_uri(obs.evidence_after_url)
        acoustic_line = ""
        if obs.local_comparison:
            acoustic_line = (
                f"<div class='meta-line'><strong>Comparación acústica:</strong> "
                f"{esc(LOCAL_COMP_LABELS.get(obs.local_comparison, obs.local_comparison))}</div>"
            )
        elif obs.acoustic_classification:
            acoustic_line = (
                f"<div class='meta-line'><strong>Análisis acústico (ref.):</strong> "
                f"{esc(ACOUSTIC_LABELS.get(obs.acoustic_classification, obs.acoustic_classification))}</div>"
            )
        contract_line = ""
        if obs.contract_match_verified and obs.contract_code:
            contract_line = (
                f"<div class='contract-strip'><strong>Contrato:</strong> {esc(obs.contract_code)} · "
                f"{esc(obs.clause_ref)} · <strong>SLA:</strong> {obs.sla_hours} h</div>"
            )
        before_html = (
            f"<img src='{before_uri}' alt='{esc(r_name)} antes' />"
            if before_uri
            else "<div class='photo-empty'>Sin foto inicial</div>"
        )
        after_html = (
            f"<img src='{after_uri}' alt='{esc(r_name)} después' />"
            if after_uri
            else "<div class='photo-empty'>Sin foto de reparación</div>"
        )
        finding_cards.append(
            "<article class='finding-card'>"
            "<div class='finding-head'>"
            f"<div><div class='finding-title'>{esc(r_name)} · {esc(s_title)}</div>"
            f"<div class='cell-sub'>ID {esc(obs.observation_id)} · Creada {esc(format_clt_datetime(obs.created_at))}</div></div>"
            f"<div class='pills'><span class='pill {sev_cls}'>{sev_lbl}</span>"
            f"<span class='pill pill-neutral'>{esc(rev_lbl)}</span></div>"
            "</div>"
            f"<p class='finding-note'>{esc(obs.inspector_note or obs.summary)}</p>"
            f"{acoustic_line}"
            f"{contract_line}"
            "<div class='photo-pair'>"
            f"<figure><figcaption>Antes (terreno)</figcaption>{before_html}</figure>"
            f"<figure><figcaption>Después (reparación)</figcaption>{after_html}</figure>"
            "</div>"
            f"<div class='meta-line'><strong>Acción recomendada:</strong> {esc(obs.recommended_action)}</div>"
            "</article>"
        )

    plan_html = ""
    if report.plan:
        rooms_li = "".join(
            f"<li>{esc(r.label)} · Pág. {r.page} · {esc(_room_name(r.room_code, None, protocols))}</li>"
            for r in report.plan.rooms
        )
        plan_html = (
            "<section class='section'>"
            "<h2>Trazabilidad del plano PDF</h2>"
            f"<p class='cell-sub'>Archivo: <strong>{esc(report.plan.filename)}</strong> · Revisión {esc(report.plan.revision)} · "
            f"SHA-256 <span class='mono'>{esc(report.plan.sha256)}</span></p>"
            f"<ol class='plan-list'>{rooms_li}</ol>"
            "</section>"
        )

    omitted_html = ""
    if report.omitted_controls:
        items = "".join(
            f"<li><strong>{esc(str(o.get('title', o.get('step_code', ''))))}</strong> "
            f"({esc(_room_name(str(o.get('room_code', '')), o.get('room_label') and str(o.get('room_label')), protocols))}): "
            f"{esc(str(o.get('reason', '')))}</li>"
            for o in report.omitted_controls
        )
        omitted_html = (
            "<section class='section'>"
            f"<h2>Controles pendientes o postergados ({len(report.omitted_controls)})</h2>"
            f"<ul class='omitted-list'>{items}</ul>"
            "</section>"
        )

    html_doc = f"""<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Informe {esc(report.unit_id)} v{report.version_no} · Águila</title>
<style>
  @page {{ size: A4; margin: 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
    background: #f3f1eb;
    color: #11181e;
    line-height: 1.48;
    -webkit-font-smoothing: antialiased;
  }}
  .page {{
    max-width: 920px;
    margin: 24px auto;
    background: #ffffff;
    border: 1px solid #d5d0c5;
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 8px 28px rgba(17, 24, 30, 0.08);
  }}
  .top-stripe {{ height: 6px; background: #1c262e; }}
  .wrap {{ padding: 32px 36px; }}
  .header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
    flex-wrap: wrap;
    border-bottom: 1px solid #e5e1d8;
    padding-bottom: 20px;
  }}
  .kicker {{
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #4b5563;
  }}
  h1 {{ margin: 4px 0 4px; font-size: 30px; letter-spacing: -0.02em; }}
  .subhead {{ color: #4b5563; font-size: 14px; }}
  .pills {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }}
  .pill {{
    display: inline-block;
    padding: 5px 12px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    border: 1px solid transparent;
  }}
  .pill-ok {{ background: #dcfce7; color: #15803d; border-color: #86efac; }}
  .pill-warn {{ background: #fef3c7; color: #a16207; border-color: #fcd34d; }}
  .pill-danger {{ background: #fee2e2; color: #b91c1c; border-color: #fca5a5; }}
  .pill-neutral {{ background: #f3f1eb; color: #2e3842; border-color: #d5d0c5; }}
  .meta-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin: 20px 0;
    padding: 16px;
    background: #f8f7f4;
    border: 1px solid #e5e1d8;
    border-radius: 12px;
  }}
  .meta-lbl {{ font-size: 11px; font-weight: 700; color: #6b7280; text-transform: uppercase; letter-spacing: 0.05em; }}
  .meta-val {{ font-size: 14px; font-weight: 700; color: #11181e; margin-top: 2px; word-break: break-word; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 24px;
  }}
  .kpi {{
    border: 1px solid #e5e1d8;
    border-radius: 12px;
    padding: 14px 16px;
    background: #ffffff;
  }}
  .kpi-num {{ font-size: 26px; font-weight: 800; font-variant-numeric: tabular-nums; margin: 4px 0; }}
  .kpi-sub {{ font-size: 12px; color: #4b5563; }}
  .bar-track {{ height: 5px; background: #e5e1d8; border-radius: 999px; margin-top: 10px; overflow: hidden; }}
  .bar-fill {{ height: 100%; background: #1c262e; }}
  .section {{ margin-top: 26px; }}
  .section h2 {{
    font-size: 15px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #2e3842;
    margin: 0 0 12px;
    padding-bottom: 6px;
    border-bottom: 1px solid #e5e1d8;
  }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{
    text-align: left;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #6b7280;
    padding: 8px 10px;
    border-bottom: 1px solid #d5d0c5;
  }}
  td {{ padding: 10px; border-bottom: 1px solid #efece6; vertical-align: top; }}
  .cell-main {{ font-weight: 600; color: #11181e; }}
  .cell-sub {{ font-size: 12px; color: #4b5563; }}
  .mono {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; }}
  .finding-card {{
    border: 1px solid #d5d0c5;
    border-radius: 12px;
    padding: 16px;
    margin-bottom: 14px;
    page-break-inside: avoid;
  }}
  .finding-head {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }}
  .finding-title {{ font-size: 15px; font-weight: 700; }}
  .finding-note {{ margin: 10px 0; font-size: 14px; }}
  .meta-line {{ font-size: 13px; color: #2e3842; margin-top: 6px; }}
  .contract-strip {{
    margin-top: 8px;
    padding: 8px 12px;
    background: #e5efea;
    border-left: 3px solid #24473b;
    border-radius: 6px;
    font-size: 13px;
  }}
  .photo-pair {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    margin: 12px 0;
  }}
  figure {{ margin: 0; }}
  figcaption {{ font-size: 11px; font-weight: 700; color: #4b5563; margin-bottom: 4px; text-transform: uppercase; }}
  figure img {{
    width: 100%;
    max-height: 240px;
    object-fit: cover;
    border-radius: 8px;
    border: 1px solid #d5d0c5;
  }}
  .photo-empty {{
    height: 150px;
    border: 1px dashed #d5d0c5;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #6b7280;
    font-size: 12px;
    background: #f8f7f4;
  }}
  .scope-box {{
    margin-top: 24px;
    padding: 14px 16px;
    background: #f8f7f4;
    border-left: 3px solid #1c262e;
    border-radius: 8px;
    font-size: 13px;
    color: #2e3842;
  }}
  .signoff {{
    margin-top: 20px;
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 20px;
    padding-top: 16px;
    border-top: 1px solid #e5e1d8;
    font-size: 13px;
  }}
  .sign-line {{ margin-top: 32px; border-top: 1px solid #9c9689; padding-top: 6px; color: #4b5563; font-size: 12px; }}
  .plan-list, .omitted-list {{ margin: 8px 0 0 18px; padding: 0; font-size: 13px; }}
  .plan-list li, .omitted-list li {{ margin-bottom: 4px; }}
  @media (max-width: 720px) {{
    .wrap {{ padding: 20px; }}
    .meta-grid, .kpi-grid, .photo-pair, .signoff {{ grid-template-columns: 1fr; }}
  }}
  @media print {{
    body {{ background: #ffffff; }}
    .page {{ margin: 0; border: 0; box-shadow: none; border-radius: 0; max-width: none; }}
  }}
</style>
</head>
<body>
<main class="page">
  <div class="top-stripe"></div>
  <div class="wrap">
    <header class="header">
      <div>
        <div class="kicker">Águila · Control de Calidad y Terminaciones</div>
        <h1>{esc(report.unit_id)}</h1>
        <div class="subhead">{esc(site_name)} · Informe <span class="mono">{esc(report.report_id)}</span></div>
      </div>
      <div class="pills">
        <span class="pill {'pill-ok' if report.report_state == 'COMPLETE' else 'pill-warn'}">{esc(state_badge)} (v{report.version_no})</span>
        <span class="pill {'pill-danger' if is_blocked else 'pill-ok'}">{'Bloqueada para entrega' if is_blocked else 'Sin bloqueos críticos'}</span>
      </div>
    </header>

    <section class="meta-grid" aria-label="Trazabilidad de inspección">
      <div><div class="meta-lbl">Inspector</div><div class="meta-val">{esc(report.inspector_id)}</div></div>
      <div><div class="meta-lbl">Fecha de emisión</div><div class="meta-val">{esc(clt_str)}</div></div>
      <div><div class="meta-lbl">Encargado destinatario</div><div class="meta-val">{esc(report.recipient_name or 'Sin asignar')}</div></div>
      <div><div class="meta-lbl">Protocolo</div><div class="meta-val">v{esc(report.protocol_version)}</div></div>
    </section>

    <section class="kpi-grid" aria-label="Indicadores de visita">
      <div class="kpi">
        <div class="meta-lbl">Completitud</div>
        <div class="kpi-num">{esc(m.completeness_label)}</div>
        <div class="kpi-sub">{m.evaluated_e} / {m.applicable_a} aplicables</div>
        <div class="bar-track"><div class="bar-fill" style="width:{m.completeness_pct or 0}%"></div></div>
      </div>
      <div class="kpi">
        <div class="meta-lbl">Cumplimiento</div>
        <div class="kpi-num">{esc(m.compliance_label)}</div>
        <div class="kpi-sub">{m.conformant_c} conformes / {m.evaluated_e} evaluados</div>
        <div class="bar-track"><div class="bar-fill" style="width:{m.compliance_pct or 0}%;background:#15803d"></div></div>
      </div>
      <div class="kpi">
        <div class="meta-lbl">Hallazgos</div>
        <div class="kpi-num">{m.observed_o}</div>
        <div class="kpi-sub">{sum(1 for o in observations if o.severity == 'CRITICAL')} críticos en visita</div>
      </div>
      <div class="kpi">
        <div class="meta-lbl">Pendientes / No aplica</div>
        <div class="kpi-num">{m.pending_p} / {m.not_applicable_na}</div>
        <div class="kpi-sub">Fórmula exacta A = C + O + P</div>
      </div>
    </section>

    <section class="section">
      <h2>Controles evaluados en la visita ({len(controls)})</h2>
      <table>
        <thead><tr><th>Recinto</th><th>Control</th><th>Estado</th><th>Evidencia</th></tr></thead>
        <tbody>{''.join(control_rows) or '<tr><td colspan="4">Sin controles registrados.</td></tr>'}</tbody>
      </table>
    </section>

    <section class="section">
      <h2>Hallazgos y evidencia ({len(observations)})</h2>
      {''.join(finding_cards) if finding_cards else "<p class='cell-sub'>No se registraron hallazgos en esta visita.</p>"}
    </section>

    {omitted_html}
    {plan_html}

    <div class="scope-box">
      <strong>Alcance y trazabilidad:</strong> {esc(report.scope_limitation_note)}
      <br />Ninguna fotografía o indicación automática cierra un hallazgo ni libera una unidad sin decisión humana autorizada.
    </div>

    <div class="signoff">
      <div><strong>Registrado en terreno por:</strong> {esc(report.inspector_id)}<div class="sign-line">Inspector · {esc(clt_str)}</div></div>
      <div><strong>Revisión y cierre por:</strong> {esc(report.recipient_name or 'Encargado de Obra')}<div class="sign-line">Firma / Validación humana de cierre</div></div>
    </div>
  </div>
</main>
</body>
</html>
"""
    return html_doc.encode("utf-8")


def build_report_bundle(
    *,
    report: InspectionReportVersion,
    site_name: str,
    protocols: InspectionProtocolsConfig | None,
    contracts: ContractsConfig | None,
    controls: list[ControlInstance],
    observations: list[ObservationRecord],
    handover_status: UnitHandoverStatus,
    vault: EvidenceVault | None = None,
) -> RenderedReportBundle:
    """Construye en un paso el PNG ejecutivo, mensajes Telegram, HTML y fotos adjuntas."""
    card_png = render_report_card_png(
        report=report,
        site_name=site_name,
        protocols=protocols,
        observations=observations,
        handover_status=handover_status,
    )
    short_caption, summary_html = render_telegram_messages(
        report=report,
        site_name=site_name,
        protocols=protocols,
        observations=observations,
        handover_status=handover_status,
    )
    html_bytes = render_executive_html_report(
        report=report,
        site_name=site_name,
        protocols=protocols,
        contracts=contracts,
        controls=controls,
        observations=observations,
        handover_status=handover_status,
        vault=vault,
    )

    photo_attachments: list[tuple[str, bytes, str]] = []
    seen_urls: set[str] = set()
    for obs in observations:
        r_name = _room_name(obs.room_code, obs.room_label, protocols)
        s_title = _step_title(obs.step_code, obs.room_code, protocols)
        for label, url in (("Antes", obs.evidence_before_url), ("Después", obs.evidence_after_url)):
            if not url or url in seen_urls or len(photo_attachments) >= 10:
                continue
            raw = _load_evidence_jpeg(vault, url)
            if raw:
                seen_urls.add(url)
                fname = f"{obs.observation_id}_{label.lower()}.jpg"
                cap = _truncate(f"{report.unit_id} · {r_name} · {s_title} ({label})", 190)
                photo_attachments.append((fname, raw, cap))

    safe_unit = re.sub(r"[^A-Za-z0-9_-]+", "_", report.unit_id)
    return RenderedReportBundle(
        report_id=report.report_id,
        card_png=card_png,
        short_caption_html=short_caption,
        summary_html=summary_html,
        html_filename=f"Informe_{safe_unit}_v{report.version_no}.html",
        html_bytes=html_bytes,
        photo_attachments=photo_attachments,
    )
