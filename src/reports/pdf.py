"""One-page CABAL inventory diagnosis PDF.

ReportLab draws the commercial deliverable directly on a single A4 canvas
(not a flowable document), which *guarantees* the one-page contract: content
can never spill onto page 2, and the bytes stay well under the 500 KB budget.

The visual system follows ``docs/BRAND.md``: CABAL is the product, Soberana IA
is the company behind it ("por Soberana IA"), and the palette, typography and
fulcrum mark come straight from the brand book. The bundled static TTFs are
registered with ReportLab's ``TTFont``/``pdfmetrics``; if a font file is ever
missing the module falls back to the built-in Helvetica faces so the report
still renders. Every number comes from the passed
:class:`~src.diagnosis.models.DiagnosisReport`; this module never recomputes
business values.
"""

from __future__ import annotations

import io
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

if TYPE_CHECKING:
    from src.diagnosis.models import DiagnosisReport

PRODUCT_NAME = "CABAL"
COMPANY_NAME = "Soberana IA"
ENDORSEMENT = "por Soberana IA"
TAGLINE = "El inventario exacto. Tu dinero en su lugar."
BRAND_SITE = "soberanaia.com"
FOOTER_TEXT = f"Generado por {PRODUCT_NAME} · {ENDORSEMENT} · {BRAND_SITE}"
PDF_TITLE = "CABAL — Diagnóstico de Salud de Inventario"
PDF_AUTHOR = COMPANY_NAME

#: Brand palette (docs/BRAND.md, section 4).
NAVY = HexColor("#0F2537")
COBALT = HexColor("#1D63ED")
TEXT = HexColor("#1C2128")
SECONDARY = HexColor("#57606A")
BORDER = HexColor("#D0D7DE")
SURFACE = HexColor("#F4F6F8")
WHITE = HexColor("#FFFFFF")

CAPITAL_FILL = HexColor("#FFF8C5")
CAPITAL_ACCENT = HexColor("#BF8700")
RISK_FILL = HexColor("#FFEBE9")
RISK_ACCENT = HexColor("#CF222E")
RECOVERY_FILL = HexColor("#DAFBE1")
RECOVERY_ACCENT = HexColor("#1A7F37")

PAGE_WIDTH = 595.27
PAGE_HEIGHT = 841.89
MARGIN = 42.0
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN

#: Client/ally logo slot (optional, right side of the header).
CLIENT_LOGO_MAX_HEIGHT = 22.0
CLIENT_LOGO_MAX_WIDTH = 86.0

FONTS_DIR = Path(__file__).resolve().parent / "fonts"
_FALLBACK_BODY = "Helvetica"
_FALLBACK_BOLD = "Helvetica-Bold"


def _register_font(
    name: str, filename: str, fallback: str, postscript_name: str | None = None
) -> str:
    """Register one bundled TTF, falling back to a built-in face if missing.

    The static files all carry the same internal PostScript name per family
    (``PlusJakartaSans-Regular``/``Inter-Regular``), so ReportLab would merge
    the weights into one PDF font. The face name is therefore rewritten to the
    unique weight name before registration.
    """
    if name in pdfmetrics.getRegisteredFontNames():
        return name
    path = FONTS_DIR / filename
    if not path.is_file():
        return fallback
    try:
        font = TTFont(name, str(path))
        font.face.name = (postscript_name or name).encode("ascii")
        pdfmetrics.registerFont(font)
    except Exception:  # noqa: BLE001 - a broken font must never break the report
        return fallback
    return name


#: Plus Jakarta Sans for headings/values, Inter for body/tables.
FONT_DISPLAY = _register_font(
    "PlusJakartaSans-Bold",
    "PlusJakartaSans-700.ttf",
    _FALLBACK_BOLD,
    postscript_name="PlusJakartaSans-Bold",
)
FONT_HEADING = _register_font(
    "PlusJakartaSans-SemiBold",
    "PlusJakartaSans-600.ttf",
    _FALLBACK_BOLD,
    postscript_name="PlusJakartaSans-SemiBold",
)
FONT_HEADING_REGULAR = _register_font(
    "PlusJakartaSans",
    "PlusJakartaSans-400.ttf",
    _FALLBACK_BODY,
    postscript_name="PlusJakartaSans-Regular",
)
FONT_BODY = _register_font(
    "Inter", "Inter-400.ttf", _FALLBACK_BODY, postscript_name="Inter-Regular"
)
FONT_BODY_MEDIUM = _register_font(
    "Inter-Medium", "Inter-500.ttf", _FALLBACK_BODY, postscript_name="Inter-Medium"
)


def build_pdf(
    report: DiagnosisReport, logo: bytes | None = None, demo_url: str | None = None
) -> bytes:
    """Render the one-page diagnosis PDF and return its bytes.

    Args:
        report: The computed diagnosis (KPIs, findings, methodology).
        logo: Optional client/ally logo image bytes (PNG/JPEG) for white-label
            headers; when ``None`` or unreadable it is simply not drawn.
        demo_url: Call-to-action link; falls back to the brand site.
    """
    buffer = io.BytesIO()
    pdf = canvas.Canvas(
        buffer,
        pagesize=(PAGE_WIDTH, PAGE_HEIGHT),
        initialFontName=FONT_BODY,
        initialFontSize=8.5,
    )
    pdf.setTitle(PDF_TITLE)
    pdf.setAuthor(PDF_AUTHOR)
    pdf.setSubject(f"{report.business_name} — Diagnóstico de Salud de Inventario")
    pdf.setCreator(f"{PRODUCT_NAME} · {ENDORSEMENT}")
    pdf.setKeywords(f"{PRODUCT_NAME}, {COMPANY_NAME}, inventario, diagnóstico, MXN")

    _draw_header(pdf, report, logo)
    _draw_title(pdf, report)
    _draw_kpis(pdf, report)
    findings_bottom = _draw_findings(pdf, report)
    methodology_top = min(findings_bottom - 24.0, 340.0)
    _draw_methodology(pdf, report, methodology_top)
    _draw_cta(pdf, report, demo_url or "https://cabal.soberanaia.com")
    _draw_footer(pdf)

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def _plural(count: int, singular: str, plural: str) -> str:
    """Render a count with its singular or plural noun (1 sucursal / 2 sucursales)."""
    return f"{count} {singular if count == 1 else plural}"


def _fit_font(
    pdf: canvas.Canvas, text: str, font: str, size: float, max_width: float, minimum: float = 7.5
) -> float:
    """Shrink a single-line label/value until it fits its container."""
    while size > minimum and pdf.stringWidth(text, font, size) > max_width:
        size -= 0.5
    return size


# --------------------------------------------------------------------- header
def _draw_cabal_mark(pdf: canvas.Canvas, x: float, top: float, height: float = 25.0) -> None:
    """Draw the fulcrum mark: two bars balanced over a solid triangle.

    Coordinates mirror ``docs/assets/cabal-logo.svg`` (mark box x 4..62,
    y 28..78), scaled to the requested height in PDF points.
    """
    scale = height / 50.0

    def px(local_x: float) -> float:
        return x + (local_x - 4.0) * scale

    def py(local_y: float) -> float:
        return top - (local_y - 28.0) * scale

    pdf.setFillColor(COBALT)
    pdf.roundRect(px(4), py(37), 58 * scale, 9 * scale, 4.5 * scale, stroke=0, fill=1)
    pdf.setFillColor(NAVY)
    pdf.roundRect(px(4), py(54), 44 * scale, 9 * scale, 4.5 * scale, stroke=0, fill=1)

    triangle = pdf.beginPath()
    triangle.moveTo(px(33), py(78))
    triangle.lineTo(px(19), py(60))
    triangle.lineTo(px(47), py(60))
    triangle.close()
    pdf.drawPath(triangle, stroke=0, fill=1)


def _draw_client_logo(pdf: canvas.Canvas, logo: bytes) -> float | None:
    """Draw an optional client logo at the top right; return its left edge."""
    try:
        image = ImageReader(io.BytesIO(logo))
        width, height = image.getSize()
    except Exception:  # noqa: BLE001 - a bad logo must never break the report
        return None
    scale = min(CLIENT_LOGO_MAX_WIDTH / width, CLIENT_LOGO_MAX_HEIGHT / height)
    draw_width = width * scale
    draw_height = height * scale
    left = PAGE_WIDTH - MARGIN - draw_width
    bottom = PAGE_HEIGHT - MARGIN - draw_height
    try:
        pdf.drawImage(image, left, bottom, width=draw_width, height=draw_height, mask="auto")
    except Exception:  # noqa: BLE001 - same fallback as above
        return None
    return left


def _draw_header(pdf: canvas.Canvas, report: DiagnosisReport, logo: bytes | None) -> None:
    """CABAL mark + wordmark + endorsement on the left, date on the right."""
    top = PAGE_HEIGHT - MARGIN
    _draw_cabal_mark(pdf, MARGIN, top - 1.0)
    mark_width = 58.0 * (25.0 / 50.0)

    wordmark_x = MARGIN + mark_width + 12.0
    pdf.setFillColor(NAVY)
    pdf.setFont(FONT_DISPLAY, 20)
    pdf.drawString(wordmark_x, top - 18.0, PRODUCT_NAME)
    pdf.setFillColor(SECONDARY)
    pdf.setFont(FONT_BODY_MEDIUM, 8)
    pdf.drawString(wordmark_x + 1.0, top - 30.5, ENDORSEMENT)

    logo_left = _draw_client_logo(pdf, logo) if logo else None
    date_right = logo_left - 12.0 if logo_left is not None else PAGE_WIDTH - MARGIN
    generated = datetime.fromisoformat(report.generated_at)
    pdf.setFillColor(SECONDARY)
    pdf.setFont(FONT_BODY, 8.5)
    pdf.drawRightString(date_right, top - 10.0, generated.strftime("%d/%m/%Y · %H:%M"))

    pdf.setStrokeColor(BORDER)
    pdf.setLineWidth(0.8)
    pdf.line(MARGIN, top - 43.0, PAGE_WIDTH - MARGIN, top - 43.0)


def _draw_title(pdf: canvas.Canvas, report: DiagnosisReport) -> None:
    pdf.setFillColor(COBALT)
    pdf.setFont(FONT_HEADING_REGULAR, 8.5)
    pdf.drawString(MARGIN, PAGE_HEIGHT - MARGIN - 58.0, TAGLINE)

    title = "DIAGNÓSTICO DE SALUD DE INVENTARIO"
    title_size = _fit_font(
        pdf, title, FONT_DISPLAY, 19.0, CONTENT_WIDTH, minimum=14.0
    )
    pdf.setFillColor(NAVY)
    pdf.setFont(FONT_DISPLAY, title_size)
    pdf.drawString(MARGIN, PAGE_HEIGHT - MARGIN - 84.0, title)

    pdf.setFillColor(NAVY)
    pdf.setFont(FONT_HEADING, 13.5)
    pdf.drawString(MARGIN, PAGE_HEIGHT - MARGIN - 104.0, report.business_name)

    pdf.setFillColor(SECONDARY)
    pdf.setFont(FONT_BODY, 8.5)
    pdf.drawString(
        MARGIN,
        PAGE_HEIGHT - MARGIN - 120.0,
        f"Periodo analizado: {report.date_range_start} a {report.date_range_end}",
    )


# ----------------------------------------------------------------------- KPIs
def _draw_kpis(pdf: canvas.Canvas, report: DiagnosisReport) -> None:
    top = PAGE_HEIGHT - MARGIN - 145.0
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
        CAPITAL_FILL,
        CAPITAL_ACCENT,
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
        RISK_FILL,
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
        f"quiebres de los últimos 30 días\n"
        f"{_plural(report.recoverable_sales.sku_count, 'SKU', 'SKUs')} con ventas no atendidas",
        RECOVERY_FILL,
        RECOVERY_ACCENT,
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
    fill: HexColor,
    accent: HexColor,
) -> None:
    pdf.setFillColor(fill)
    pdf.setStrokeColor(BORDER)
    pdf.setLineWidth(0.8)
    pdf.roundRect(x, y, width, height, 6, stroke=1, fill=1)

    pdf.setFillColor(accent)
    pdf.roundRect(x + 12, y + height - 18, 36, 3.5, 1.75, stroke=0, fill=1)

    inner_width = width - 24
    pdf.setFillColor(accent)
    label_font = _fit_font(pdf, label, FONT_HEADING, 8.5, inner_width, minimum=7.0)
    pdf.setFont(FONT_HEADING, label_font)
    pdf.drawString(x + 12, y + height - 32, label)

    pdf.setFillColor(TEXT)
    value_font = _fit_font(pdf, value, FONT_DISPLAY, 16.0, inner_width, minimum=9.0)
    pdf.setFont(FONT_DISPLAY, value_font)
    pdf.drawString(x + 12, y + height - 58, value)

    pdf.setFillColor(SECONDARY)
    pdf.setFont(FONT_BODY, 7.5)
    lines = (
        description.split("\n")
        if "\n" in description
        else simpleSplit(description, FONT_BODY, 7.5, inner_width)
    )
    for offset, line in enumerate(lines[:2]):
        pdf.drawString(x + 12, y + 25 - offset * 10, line)


# ------------------------------------------------------------------- findings
def _draw_findings(pdf: canvas.Canvas, report: DiagnosisReport) -> float:
    """Draw the top findings and return the y of the lowest block."""
    section_top = PAGE_HEIGHT - MARGIN - 300.0
    pdf.setFillColor(COBALT)
    pdf.rect(MARGIN, section_top - 1.0, 4, 13, stroke=0, fill=1)
    pdf.setFillColor(NAVY)
    pdf.setFont(FONT_HEADING, 12)
    pdf.drawString(MARGIN + 12, section_top, "TOP 3 HALLAZGOS")

    cursor = section_top - 22
    for finding in report.findings[:3]:
        detail_lines = simpleSplit(
            finding.detail, FONT_BODY, 9.5, CONTENT_WIDTH - 40
        )[:2]
        block_height = 14 + 10 * len(detail_lines) + 10
        pdf.setFillColor(SURFACE)
        pdf.setStrokeColor(BORDER)
        pdf.setLineWidth(0.8)
        pdf.roundRect(
            MARGIN, cursor - block_height, CONTENT_WIDTH, block_height, 4, stroke=1, fill=1
        )

        pdf.setFillColor(NAVY)
        pdf.circle(MARGIN + 16, cursor - 14, 8, stroke=0, fill=1)
        pdf.setFillColor(WHITE)
        pdf.setFont(FONT_HEADING, 9)
        pdf.drawCentredString(MARGIN + 16, cursor - 17, str(finding.order))

        pdf.setFillColor(NAVY)
        pdf.setFont(FONT_HEADING, 10.5)
        pdf.drawString(MARGIN + 32, cursor - 17, finding.title)
        pdf.setFillColor(SECONDARY)
        pdf.setFont(FONT_BODY, 9.5)
        for offset, line in enumerate(detail_lines):
            pdf.drawString(MARGIN + 32, cursor - 30 - offset * 11, line)
        cursor -= block_height + 10
    return cursor + 10


# --------------------------------------------------------------- methodology
def _draw_methodology(pdf: canvas.Canvas, report: DiagnosisReport, top: float) -> float:
    """Draw the methodology note in a surface panel; return its bottom edge."""
    methodology = report.methodology
    history = f"{_plural(methodology.history_months, 'mes', 'meses')} de historia,"
    coverage = (
        f"{_plural(methodology.sku_count, 'SKU', 'SKUs')} y "
        f"{_plural(methodology.branch_count, 'sucursal', 'sucursales')}."
    )
    lines = [
        (
            "Diagnóstico con heurísticas de rotación y cobertura "
            f"(medias móviles de 7, 30 y 90 días) sobre {history}"
        ),
        f"{coverage} El pronóstico con modelos se activa al conectar el histórico completo.",
    ]
    height = 66.0
    pdf.setFillColor(SURFACE)
    pdf.setStrokeColor(BORDER)
    pdf.setLineWidth(0.8)
    pdf.roundRect(MARGIN, top - height, CONTENT_WIDTH, height, 6, stroke=1, fill=1)
    pdf.setFillColor(COBALT)
    pdf.roundRect(MARGIN, top - height + 10, 3.5, height - 20, 1.75, stroke=0, fill=1)

    pdf.setFillColor(NAVY)
    pdf.setFont(FONT_HEADING, 9)
    pdf.drawString(MARGIN + 16, top - 20, "METODOLOGÍA")

    pdf.setFillColor(SECONDARY)
    pdf.setFont(FONT_BODY, 8.2)
    for offset, line in enumerate(lines):
        pdf.drawString(MARGIN + 16, top - 36 - offset * 10.5, line)
    return top - height


def _draw_cta(pdf: canvas.Canvas, report: DiagnosisReport, demo_url: str) -> None:
    y = 150.0
    height = 58.0
    pdf.setFillColor(SURFACE)
    pdf.setStrokeColor(BORDER)
    pdf.setLineWidth(0.8)
    pdf.roundRect(MARGIN, y, CONTENT_WIDTH, height, 6, stroke=1, fill=1)
    pdf.setFillColor(COBALT)
    pdf.roundRect(MARGIN, y + 10, 3.5, height - 20, 1.75, stroke=0, fill=1)

    pdf.setFillColor(NAVY)
    pdf.setFont(FONT_HEADING, 11)
    pdf.drawString(
        MARGIN + 16,
        y + height - 22,
        "¿Quieres ver esto implementado en tu operación real?",
    )
    pdf.setFillColor(COBALT)
    pdf.setFont(FONT_BODY_MEDIUM, 10)
    pdf.drawString(
        MARGIN + 16, y + height - 40, f"Explora la demo en vivo: {demo_url}"
    )


def _draw_footer(pdf: canvas.Canvas) -> None:
    pdf.setStrokeColor(BORDER)
    pdf.setLineWidth(0.5)
    pdf.line(MARGIN, 74, PAGE_WIDTH - MARGIN, 74)
    pdf.setFillColor(SECONDARY)
    pdf.setFont(FONT_BODY, 8)
    pdf.drawCentredString(PAGE_WIDTH / 2, 60, FOOTER_TEXT)
