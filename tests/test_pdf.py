"""Tests for the one-page CABAL diagnosis PDF.

Uses the shared deterministic panel and verifies the commercial contract of
the deliverable: a valid PDF, exactly one page, under 500 KB, the CABAL brand
header/footer, the three KPI cards in MXN and the bundled brand typography.
"""

from __future__ import annotations

import base64
import io
import re
from pathlib import Path
from types import SimpleNamespace

import pypdf
import pytest
from reportlab.pdfbase import pdfmetrics
from src.config import get_settings
from src.diagnosis.models import DiagnosisReport, MethodologySummary
from src.diagnosis.service import DiagnosisService
from src.reports import cli
from src.reports import pdf as pdf_module
from src.reports.cli import _slugify, generate_diagnosis_pdf
from src.reports.pdf import FOOTER_TEXT, TAGLINE, build_pdf

MAX_PDF_BYTES = 500 * 1024


@pytest.fixture(scope="module")
def report(dataset: SimpleNamespace) -> DiagnosisReport:
    service = DiagnosisService(data_dir=dataset.data_dir, artifacts_dir=dataset.data_dir)
    return service.report(business_name="Ferretería Prueba")


def _read(pdf_bytes: bytes) -> pypdf.PdfReader:
    return pypdf.PdfReader(io.BytesIO(pdf_bytes))


def _text(pdf_bytes: bytes) -> str:
    """Page text with whitespace normalized, so line wrapping does not matter."""
    return " ".join(_read(pdf_bytes).pages[0].extract_text().split())


def test_pdf_is_valid_single_page(report: DiagnosisReport) -> None:
    pdf_bytes = build_pdf(report)
    assert pdf_bytes.startswith(b"%PDF-")
    reader = _read(pdf_bytes)
    assert len(reader.pages) == 1
    assert len(pdf_bytes) < MAX_PDF_BYTES


def test_pdf_contains_business_name_and_kpis(report: DiagnosisReport) -> None:
    text = _text(build_pdf(report))
    assert "Ferretería Prueba" in text
    assert "CABAL" in text
    assert "DIAGNÓSTICO DE SALUD DE INVENTARIO" in text
    assert "CAPITAL DORMIDO" in text
    assert "RIESGO DE QUIEBRE" in text
    assert "VENTAS RECUPERABLES" in text
    assert "$600.00 MXN" in text
    assert report.stockout_risk.lost_sales_money.formatted in text
    assert report.recoverable_sales.money.formatted in text
    assert "con quiebre inminente" in text
    assert "2 SKUs de baja rotación (>6 meses de inventario)" in text
    assert "TOP 3 HALLAZGOS" in text


def test_pdf_brand_header_footer_and_tagline(report: DiagnosisReport) -> None:
    text = _text(build_pdf(report))
    assert text.startswith("CABAL")
    assert "por Soberana IA" in text
    assert TAGLINE in text
    assert FOOTER_TEXT in text
    assert "SOBERANA IA" not in text
    assert re.search(r"\d{2}/\d{2}/\d{4} · \d{2}:\d{2}", text)
    assert "METODOLOGÍA" in text


def test_pdf_metadata_and_cta(report: DiagnosisReport) -> None:
    reader = _read(build_pdf(report, demo_url="https://x.example/demo"))
    text = reader.pages[0].extract_text()
    assert reader.metadata is not None
    assert reader.metadata.title == "CABAL — Diagnóstico de Salud de Inventario"
    assert reader.metadata.author == "Soberana IA"
    assert "Ferretería Prueba" in reader.metadata.subject
    assert "Explora la demo" in text
    assert "https://x.example/demo" in text
    assert "METODOLOGÍA" in text


def test_pdf_embeds_bundled_brand_fonts(report: DiagnosisReport) -> None:
    registered = set(pdfmetrics.getRegisteredFontNames())
    assert {
        "PlusJakartaSans-Bold",
        "PlusJakartaSans-SemiBold",
        "PlusJakartaSans",
        "Inter",
        "Inter-Medium",
    } <= registered

    reader = _read(build_pdf(report))
    fonts = reader.pages[0]["/Resources"]["/Font"]
    base_fonts = {str(font.get_object()["/BaseFont"]) for font in fonts.values()}
    assert any("PlusJakartaSans" in font for font in base_fonts)
    assert any("Inter" in font for font in base_fonts)
    assert not any("Helvetica" in font for font in base_fonts)


def test_font_registration_falls_back_when_file_is_missing() -> None:
    fallback = pdf_module._register_font("MissingBrandFont", "missing.ttf", "Helvetica")
    assert fallback == "Helvetica"


def test_pdf_uses_documented_brand_palette() -> None:
    expected = {
        "NAVY": "0x0f2537",
        "COBALT": "0x1d63ed",
        "TEXT": "0x1c2128",
        "SECONDARY": "0x57606a",
        "BORDER": "0xd0d7de",
        "SURFACE": "0xf4f6f8",
        "CAPITAL_FILL": "0xfff8c5",
        "CAPITAL_ACCENT": "0xbf8700",
        "RISK_FILL": "0xffebe9",
        "RISK_ACCENT": "0xcf222e",
        "RECOVERY_FILL": "0xdafbe1",
        "RECOVERY_ACCENT": "0x1a7f37",
    }
    for attribute, hexval in expected.items():
        assert getattr(pdf_module, attribute).hexval() == hexval


def test_pdf_methodology_is_honest(report: DiagnosisReport) -> None:
    """The heuristic KPIs must not be attributed to the forecasting models."""
    text = _text(build_pdf(report))
    assert "heurísticas de rotación y cobertura" in text
    assert "medias móviles de 7, 30 y 90 días" in text
    assert "pronóstico con modelos" in text
    for forbidden in ("XGBoost", "Prophet", "Croston", "MASE", "híbrido"):
        assert forbidden not in text


def test_pdf_copy_singular_plural(report: DiagnosisReport) -> None:
    text = _text(build_pdf(report))
    assert "4 meses" in text
    assert "1 sucursal" in text
    assert "1 SKU crítico" in text
    assert "1 SKU con reabasto inteligente" in text
    assert "2 SKUs de baja rotación" in text
    assert "1 SKU · con reabasto inteligente" not in text
    assert "1 sucursales" not in text

    single = report.model_copy(
        update={"methodology": MethodologySummary(history_months=1, sku_count=1, branch_count=1)}
    )
    single_text = _text(build_pdf(single))
    assert "1 mes de historia" in single_text
    assert "1 SKU y 1 sucursal" in single_text


def test_pdf_with_invalid_logo_still_renders(report: DiagnosisReport) -> None:
    pdf_bytes = build_pdf(report, logo=b"this is not an image")
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(_read(pdf_bytes).pages) == 1


def test_cli_generates_file(tmp_path: Path, dataset: SimpleNamespace) -> None:
    path, generated = generate_diagnosis_pdf(
        business_id="demo",
        business_name="Tlapalería Sur",
        output_dir=tmp_path,
        data_dir=dataset.data_dir,
        artifacts_dir=dataset.data_dir,
    )
    assert path.exists()
    assert path.name.startswith("diagnostico-tlapaleria-sur-")
    assert path.suffix == ".pdf"
    assert generated.business_name == "Tlapalería Sur"
    assert path.stat().st_size < MAX_PDF_BYTES


def test_demo_url_setting_default() -> None:
    settings = get_settings()
    assert settings.demo_url == "https://cabal.soberanaia.com"


def test_slugify() -> None:
    assert _slugify("Ferretería Demo") == "ferreteria-demo"
    assert _slugify("  Tlapalería #42 ! ") == "tlapaleria-42"
    assert _slugify("---") == "demo"


def test_build_pdf_accepts_trusted_local_logo(report: DiagnosisReport) -> None:
    """``build_pdf`` keeps its optional logo argument for trusted/local callers."""
    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
    )
    pdf_bytes = build_pdf(report, logo=png)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(_read(pdf_bytes).pages) == 1


def test_cli_has_no_remote_logo_fetch() -> None:
    """The SSRF surface is gone: neither a fetch helper nor a remote logo parameter."""
    assert not hasattr(cli, "_fetch_logo")
    with pytest.raises(TypeError):
        generate_diagnosis_pdf(business_id="demo", logo_url="https://example.com/logo.png")


def test_cli_rejects_logo_url_flag() -> None:
    with pytest.raises(SystemExit):
        cli.main(["--logo-url", "https://example.com/logo.png"])
