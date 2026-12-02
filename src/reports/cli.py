"""CLI for the one-page diagnosis PDF (``make diagnostico``).

Usage::

    python -m src.reports.cli --business demo --name "Ferretería Demo"

Writes ``output/diagnostico-ferreteria-demo-YYYYMMDD.pdf`` and prints the
three executive KPIs so the command doubles as a quick smoke test of the
diagnosis pipeline.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

from src.config import get_settings

from ..diagnosis.models import DiagnosisReport
from ..diagnosis.service import DiagnosisService
from .pdf import build_pdf

DEFAULT_OUTPUT_DIR = "output"


def _slugify(value: str) -> str:
    """Lowercase, accent-free, dash-separated slug for file names."""
    decomposed = unicodedata.normalize("NFKD", value)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    slug = re.sub(r"[^a-z0-9]+", "-", plain.casefold()).strip("-")
    return slug or "demo"


def _output_path(output_dir: Path, name: str) -> Path:
    stamp = date.today().strftime("%Y%m%d")
    return output_dir / f"diagnostico-{_slugify(name)}-{stamp}.pdf"


def generate_diagnosis_pdf(
    business_id: str,
    business_name: str | None = None,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    data_dir: str | Path | None = None,
    artifacts_dir: str | Path | None = None,
) -> tuple[Path, DiagnosisReport]:
    """Run the diagnosis and write the one-page PDF; return ``(path, report)``.

    The report never downloads remote assets: ``build_pdf`` keeps its optional
    logo argument for trusted callers that already hold local image bytes.
    """
    settings = get_settings()
    service = DiagnosisService(
        data_dir=data_dir if data_dir is not None else settings.data_dir,
        artifacts_dir=artifacts_dir if artifacts_dir is not None else settings.artifacts_dir,
    )
    report = service.report(business_id=business_id, business_name=business_name)
    pdf_bytes = build_pdf(report, demo_url=settings.demo_url)

    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    name = business_name or business_id
    path = _output_path(directory, name)
    path.write_bytes(pdf_bytes)
    return path, report


def _print_summary(report: DiagnosisReport, path: Path, size_bytes: int) -> None:
    print(f"PDF generado: {path} ({size_bytes / 1024:.1f} KB)")
    print(f"  Empresa: {report.business_name} ({report.business_id})")
    print(f"  Capital dormido: {report.dormant_capital.money.formatted}")
    print(
        f"  Riesgo de quiebre: {report.stockout_risk.critical_sku_count} SKUs "
        f"({report.stockout_risk.lost_sales_money.formatted} en riesgo)"
    )
    print(f"  Ventas recuperables: {report.recoverable_sales.money.formatted}/mes")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m src.reports.cli",
        description="Genera el PDF de diagnóstico de salud de inventario (1 página).",
    )
    parser.add_argument("--business", default="demo", help="business id (tenant ingestado o demo)")
    parser.add_argument("--name", default=None, help="nombre comercial para el encabezado")
    parser.add_argument("--out", default=DEFAULT_OUTPUT_DIR, help="directorio de salida")
    args = parser.parse_args(argv)

    try:
        path, report = generate_diagnosis_pdf(
            business_id=args.business,
            business_name=args.name,
            output_dir=args.out,
        )
    except Exception as exc:  # noqa: BLE001 - CLI boundary: show the operator a clean error
        print(f"Error al generar el diagnóstico: {exc}", file=sys.stderr)
        return 1

    _print_summary(report, path, path.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
