"""One-page executive PDF of the inventory diagnosis (M9.1).

ReportLab was chosen over WeasyPrint deliberately: it is a pure-Python pip
install, so the slim Docker image needs no libpango/libcairo system packages
and the test suite renders real PDFs without a browser stack. The layout is
drawn directly on a single A4 canvas (not a flowable document), which
*guarantees* the one-page contract of the commercial deliverable: content can
never spill onto page 2, and the bytes stay well under the 500 KB budget
(typically ~15 KB).

The design mirrors the executive mockup: brand header, three KPI boxes, the
"top 3 hallazgos", a methodology footer and the demo call-to-action. All copy
is Spanish (Mexico) and every number comes from the
:class:`~src.diagnosis.models.DiagnosisReport` passed in — this module never
recomputes business values.
"""

from __future__ import annotations

import io
from datetime import datetime
from typing import TYPE_CHECKING

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfgen import canvas

if TYPE_CHECKING:
    from src.diagnosis.models import DiagnosisReport

BRAND_NAME = "SOBERANA IA"
BRAND_SITE = "soberanaia.com"

NAVY = HexColor("#1F3A5F")
SLATE = HexColor("#4B5563")
LIGHT_SLATE = HexColor("#9CA3AF")
RULE = HexColor("#D7DCE3")
BOX_FILL = HexColor("#F4F6F9")
BOX_STROKE = HexColor("#D7DCE3")
CTA_FILL = HexColor("#E8EFF8")
RISK_ACCENT = HexColor("#B42318")
GREEN_ACCENT = HexColor("#067647")

PAGE_WIDTH = 595.27
PAGE_HEIGHT = 841.89
MARGIN = 42.0
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN

#: Absolute size cap for the client logo (keeps the header one line tall).
LOGO_MAX_HEIGHT = 30.0
LOGO_MAX_WIDTH = 120.0


def build_pdf(
    report: DiagnosisReport, logo: bytes | None = None, demo_url: str | None = None
) -> bytes:
    """Render the one-page diagnosis PDF and return its bytes.

    Args:
        report: The computed diagnosis (KPIs, findings, methodology).
        logo: Optional client logo image bytes (PNG/JPEG); when ``None`` or
            unreadable the brand wordmark is used instead.
        demo_url: Call-to-action link; falls back to the brand site.
    """
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(PAGE_WIDTH, PAGE_HEIGHT))
    pdf.setTitle("Diagnóstico de salud de inventario")
    pdf.setAuthor(BRAND_NAME)
    pdf.setSubject(f"{report.business_name} — diagnóstico de inventario")

    _draw_header(pdf, report, logo)
    _draw_title(pdf, report)
    _draw_kpis(pdf, report)
    _draw_findings(pdf, report)
    _draw_methodology(pdf, report)
    _draw_cta(pdf, report, demo_url or f"https://{BRAND_SITE}/demo")
    _draw_footer(pdf, report)

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _plural(count: int, singular: str, plural: str) -> str:
    """Render a count with its singular or plural noun (1 sucursal / 2 sucursales)."""
    return f"{count} {singular if count == 1 else plural}"


# --------------------------------------------------------------------- header
def _draw_header(pdf: canvas.Canvas, report: DiagnosisReport, logo: bytes | None) -> None:
    """Brand wordmark (or client logo) on the left, generation date on the right."""
    cursor = MARGIN
    if logo is not None:
        cursor = _draw_logo(pdf, logo, MARGIN) + 14.0
    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 15)
    pdf.drawString(cursor, PAGE_HEIGHT - MARGIN - 14, BRAND_NAME)

    generated = datetime.fromisoformat(report.generated_at)
    pdf.setFillColor(SLATE)
    pdf.setFont("Helvetica", 9)
    pdf.drawRightString(
        PAGE_WIDTH - MARGIN,
        PAGE_HEIGHT - MARGIN - 12,
        generated.strftime("%d/%m/%Y · %H:%M"),
    )
    pdf.setStrokeColor(RULE)
    pdf.setLineWidth(1)
    pdf.line(MARGIN, PAGE_HEIGHT - MARGIN - 26, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - MARGIN - 26)


def _draw_logo(pdf: canvas.Canvas, logo: bytes, x: float) -> float:
    """Draw the client logo preserving aspect ratio; return its right edge.

    Any decoding failure falls back to width ``x`` (the logo is simply not
    drawn and the wordmark takes its place).
    """
    try:
        image = ImageReader(io.BytesIO(logo))
        width, height = image.getSize()
    except Exception:  # noqa: BLE001 - a bad logo must never break the report
        return x
    scale = min(LOGO_MAX_WIDTH / width, LOGO_MAX_HEIGHT / height)
    draw_width = width * scale
    draw_height = height * scale
    baseline = PAGE_HEIGHT - MARGIN - 14 - draw_height / 2 + 7
    try:
        pdf.drawImage(image, x, baseline, width=draw_width, height=draw_height, mask="auto")
    except Exception:  # noqa: BLE001 - same fallback as above
        return x
    return x + draw_width


def _draw_title(pdf: canvas.Canvas, report: DiagnosisReport) -> None:
    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 19)
    pdf.drawString(MARGIN, PAGE_HEIGHT - MARGIN - 58, "DIAGNÓSTICO DE SALUD DE INVENTARIO")
    pdf.setFillColor(SLATE)
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawString(MARGIN, PAGE_HEIGHT - MARGIN - 78, report.business_name)
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(LIGHT_SLATE)
    pdf.drawString(
        MARGIN,
        PAGE_HEIGHT - MARGIN - 93,
        f"Periodo analizado: {report.date_range_start} a {report.date_range_end}",
    )


# ----------------------------------------------------------------------- KPIs
def _fitted_font(
    pdf: canvas.Canvas, text: str, font: str, size: float, max_width: float, minimum: float = 7.5
) -> float:
    """Shrink a single-line label/value until it fits the KPI card."""
    while size > minimum and pdf.stringWidth(text, font, size) > max_width:
        size -= 0.5
    return size


def _draw_kpis(pdf: canvas.Canvas, report: DiagnosisReport) -> None:
    top = PAGE_HEIGHT - MARGIN - 145
    gap = 10.0
    box_width = (CONTENT_WIDTH - 2 * gap) / 3
    box_height = 96.0

    _draw_kpi_box(
        pdf,
        MARGIN,
        top - box_height,
        box_width,
        box_height,
        "CAPITAL DORMIDO",
        report.dormant_capital.money.formatted,
        f"{_plural(report.dormant_capital.sku_count, 'SKU', 'SKUs')} "
        "de baja rotación\n(>6 meses de inventario)",
        SLATE,
    )
    _draw_kpi_box(
        pdf,
        MARGIN + box_width + gap,
        top - box_height,
        box_width,
        box_height,
        "RIESGO DE QUIEBRE",
        report.stockout_risk.lost_sales_money.formatted,
        f"{_plural(report.stockout_risk.critical_sku_count, 'SKU crítico', 'SKUs críticos')} "
        "con quiebre inminente",
        RISK_ACCENT,
    )
    _draw_kpi_box(
        pdf,
        MARGIN + 2 * (box_width + gap),
        top - box_height,
        box_width,
        box_height,
        "VENTAS RECUPERABLES",
        report.recoverable_sales.money.formatted,
        f"por mes\n{_plural(report.recoverable_sales.sku_count, 'SKU', 'SKUs')} "
        "con reabasto inteligente",
        GREEN_ACCENT,
    )


def _draw_kpi_box(
    pdf: canvas.Canvas,
    x: float,
    y: float,
    width: float,
    height: float,
    label: str,
    value: str,
    description: str,
    accent: HexColor,
) -> None:
    pdf.setFillColor(BOX_FILL)
    pdf.setStrokeColor(BOX_STROKE)
    pdf.roundRect(x, y, width, height, 6, stroke=1, fill=1)
    pdf.setFillColor(accent)
    pdf.rect(x, y + height - 4, 34, 4, stroke=0, fill=1)

    inner_width = width - 24
    pdf.setFillColor(LIGHT_SLATE)
    label_font = _fitted_font(pdf, label, "Helvetica-Bold", 8.5, inner_width, minimum=7.0)
    pdf.setFont("Helvetica-Bold", label_font)
    pdf.drawString(x + 12, y + height - 22, label)
    pdf.setFillColor(NAVY)
    value_font = _fitted_font(pdf, value, "Helvetica-Bold", 16.0, inner_width, minimum=9.0)
    pdf.setFont("Helvetica-Bold", value_font)
    pdf.drawString(x + 12, y + height - 48, value)
    pdf.setFillColor(SLATE)
    pdf.setFont("Helvetica", 7.5)
    lines = description.split("\n") if "\n" in description else simpleSplit(
        description, "Helvetica", 7.5, inner_width
    )
    for offset, line in enumerate(lines[:2]):
        pdf.drawString(x + 12, y + 25 - offset * 10, line)


# ------------------------------------------------------------------- findings
def _draw_findings(pdf: canvas.Canvas, report: DiagnosisReport) -> None:
    section_top = PAGE_HEIGHT - MARGIN - 300
    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(MARGIN, section_top, "TOP 3 HALLAZGOS")

    cursor = section_top - 22
    for finding in report.findings[:3]:
        detail_lines = simpleSplit(finding.detail, "Helvetica", 9.5, CONTENT_WIDTH - 40)[:2]
        block_height = 14 + 10 * len(detail_lines) + 10
        pdf.setFillColor(BOX_FILL)
        pdf.setStrokeColor(BOX_STROKE)
        pdf.roundRect(
            MARGIN, cursor - block_height, CONTENT_WIDTH, block_height, 4, stroke=1, fill=1
        )

        pdf.setFillColor(NAVY)
        pdf.circle(MARGIN + 16, cursor - 14, 8, stroke=0, fill=1)
        pdf.setFillColor(HexColor("#FFFFFF"))
        pdf.setFont("Helvetica-Bold", 9)
        pdf.drawCentredString(MARGIN + 16, cursor - 17, str(finding.order))

        pdf.setFillColor(NAVY)
        pdf.setFont("Helvetica-Bold", 10.5)
        pdf.drawString(MARGIN + 32, cursor - 17, finding.title)
        pdf.setFillColor(SLATE)
        pdf.setFont("Helvetica", 9.5)
        for offset, line in enumerate(detail_lines):
            pdf.drawString(MARGIN + 32, cursor - 30 - offset * 11, line)
        cursor -= block_height + 10


# --------------------------------------------------------------- methodology
def _draw_methodology(pdf: canvas.Canvas, report: DiagnosisReport) -> None:
    methodology = report.methodology
    text = (
        "Metodología: diagnóstico con heurísticas de rotación y cobertura "
        "(medias móviles de 7, 30 y 90 días) sobre "
        f"{_plural(methodology.history_months, 'mes', 'meses')} de historia, "
        f"{_plural(methodology.sku_count, 'SKU', 'SKUs')} y "
        f"{_plural(methodology.branch_count, 'sucursal', 'sucursales')}. "
        "El pronóstico con modelos se activa al conectar el histórico completo."
    )
    pdf.setFillColor(LIGHT_SLATE)
    pdf.setFont("Helvetica-Oblique", 8.5)
    for offset, line in enumerate(simpleSplit(text, "Helvetica-Oblique", 8.5, CONTENT_WIDTH)):
        pdf.drawString(MARGIN, 200 - offset * 11, line)


def _draw_cta(pdf: canvas.Canvas, report: DiagnosisReport, demo_url: str) -> None:
    y = 120.0
    height = 58.0
    pdf.setFillColor(CTA_FILL)
    pdf.setStrokeColor(NAVY)
    pdf.roundRect(MARGIN, y, CONTENT_WIDTH, height, 6, stroke=1, fill=1)
    pdf.setFillColor(NAVY)
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(
        MARGIN + 14, y + height - 22, "¿Quieres ver esto implementado en tu operación real?"
    )
    pdf.setFont("Helvetica", 10)
    pdf.drawString(MARGIN + 14, y + height - 40, f"→ Agenda una demo de 20 min: {demo_url}")


def _draw_footer(pdf: canvas.Canvas, report: DiagnosisReport) -> None:
    generated = datetime.fromisoformat(report.generated_at)
    pdf.setStrokeColor(RULE)
    pdf.setLineWidth(0.5)
    pdf.line(MARGIN, 74, PAGE_WIDTH - MARGIN, 74)
    pdf.setFillColor(LIGHT_SLATE)
    pdf.setFont("Helvetica", 8)
    pdf.drawCentredString(
        PAGE_WIDTH / 2,
        60,
        f"Generado por {BRAND_NAME} · {BRAND_SITE} · {generated.strftime('%d/%m/%Y')} "
        f"· {report.business_id}",
    )
