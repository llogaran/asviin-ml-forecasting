"""Tests for the one-page diagnosis PDF (M9.1).

Uses the shared deterministic panel and verifies the commercial contract of
the deliverable: a valid PDF, exactly one page, under 500 KB, with the
business name and the three KPI headers present.
"""

from __future__ import annotations

import base64
import io
from pathlib import Path
from types import SimpleNamespace

import pypdf
import pytest
from src.config import get_settings
from src.diagnosis.models import DiagnosisReport, MethodologySummary
from src.diagnosis.service import DiagnosisService
from src.reports import cli
from src.reports.cli import _slugify, generate_diagnosis_pdf
from src.reports.pdf import build_pdf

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


def test_pdf_metadata_and_cta(report: DiagnosisReport) -> None:
    reader = _read(build_pdf(report, demo_url="https://x.example/demo"))
    text = reader.pages[0].extract_text()
    assert reader.metadata is not None
    assert reader.metadata.title == "Diagnóstico de salud de inventario"
    assert "Agenda una demo" in text
    assert "https://x.example/demo" in text
    assert "Metodología" in text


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
    assert settings.demo_url == "https://soberanaia.com/demo"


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
