"""Tests for the inventory diagnosis computation (M9.1).

The shared ``dataset`` fixture (``tests/conftest.py``) builds a deterministic
panel whose KPI values can be verified to the peso.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from src.diagnosis import service as service_module
from src.diagnosis.models import DiagnosisReport
from src.diagnosis.service import (
    DEAD_STOCK_MAX_SALES,
    SAFETY_STOCK_DAYS,
    SUGGESTION_EXTRA_DAYS,
    DiagnosisDataError,
    DiagnosisService,
    InvalidBusinessId,
    InvalidDateRange,
    TenantNotFound,
)


@pytest.fixture(scope="module")
def service(dataset: SimpleNamespace) -> DiagnosisService:
    return DiagnosisService(data_dir=dataset.data_dir, artifacts_dir=dataset.data_dir)


@pytest.fixture(scope="module")
def report(service: DiagnosisService) -> DiagnosisReport:
    return service.report(business_name="Ferretería Prueba")


def test_kpis_are_exact(report: DiagnosisReport) -> None:
    # A: mean30=2, stock=10 -> cover 5 < risk_days 12 (lead 5 + safety 7).
    assert report.stockout_risk.critical_sku_count == 1
    # A deficit = 2*12 - 10 = 14 units * $10 = $140.
    assert report.stockout_risk.lost_sales_money.amount == pytest.approx(140.0)
    assert report.stockout_risk.lost_sales_money.formatted == "$140.00 MXN"

    # B dormant by cover (100/0.1=1000 days) worth 100*$4; C dead worth 20*$10.
    assert report.dormant_capital.money.amount == pytest.approx(600.0)
    assert report.dormant_capital.sku_count == 2

    # A has 2 observed stockout days in the last 30 days: 2 * 2 units * $10 = $40.
    assert report.recoverable_sales.money.amount == pytest.approx(40.0)
    assert report.recoverable_sales.sku_count == 1


def test_recommendation_formula(report: DiagnosisReport) -> None:
    (recommendation,) = report.recommendations
    assert recommendation.product_id == "P-A"
    assert recommendation.product_name == "Martillo"
    # Suggested = mean30 * (lead + safety + 7) - stock = 2*19 - 10 = 28.
    expected = 2.0 * (5 + SAFETY_STOCK_DAYS + SUGGESTION_EXTRA_DAYS) - 10.0
    assert recommendation.suggested_units == pytest.approx(expected)
    # Sells every single day -> maximum regularity -> 95% confidence.
    assert recommendation.confidence_pct == 95
    assert recommendation.days_of_cover == pytest.approx(5.0)
    assert recommendation.unit_price_mxn == pytest.approx(10.0)


def test_suggested_units_round_up_to_whole_pieces(tmp_path: Path) -> None:
    """Piezas sugeridas se compran enteras: 37.5 -> 38 (nunca 37.5)."""

    data_dir = tmp_path / "data"
    processed = data_dir / "processed"
    processed.mkdir(parents=True)
    rows = []
    for day in range(120):
        rows.append(
            {
                "date": pd.Timestamp("2026-08-01") + pd.Timedelta(days=day),
                "business_id": "BIZ-001",
                "branch_id": "B-01",
                "product_id": "P-X",
                "category": "Herramientas",
                "unit": "pza",
                "units_sold": 2.5,
                "revenue_mxn": 25.0,
                "cost_mxn": 10.0,
                "cancelled_units": 0.0,
                "pending_units": 0.0,
                "stock_on_hand": 10.0,
                "stockout_flag": 1 if day >= 118 else 0,
                "promo": 0,
                "unit_price_mxn": 10.0,
                "unit_cost_mxn": 4.0,
                "lead_time_days": 5,
                "demand_pattern": "smooth",
                "abc_class": "A",
            }
        )
    pd.DataFrame(rows).to_csv(processed / "demand_daily.csv", index=False)
    raw = data_dir / "raw"
    raw.mkdir()
    pd.DataFrame({"product_id": ["P-X"], "name": ["Tornillo"]}).to_csv(
        raw / "products.csv", index=False
    )

    report = DiagnosisService(data_dir=data_dir, artifacts_dir=data_dir).report(
        business_name="Prueba"
    )
    (recommendation,) = report.recommendations
    # 2.5 unidades/día * (5 lead + 7 seguridad + 7 extra) - 10 stock = 37.5
    assert recommendation.suggested_units == 38
    assert isinstance(recommendation.suggested_units, int)
    assert "pedir 38 pzas" in report.findings[0].detail
    assert any("pide 38 pzas" in alert.message for alert in report.alerts)


def test_findings_and_alerts(report: DiagnosisReport) -> None:
    assert [finding.order for finding in report.findings] == [1, 2, 3]
    assert "se agotará en 5 días" in report.findings[0].detail
    assert "Nivel de servicio: 95%" in report.findings[0].detail
    assert "Confianza" not in report.findings[0].detail
    assert "Valor inmovilizado" in report.findings[1].detail
    assert "sin rotación" in report.findings[1].title

    alert = next(alert for alert in report.alerts if alert.severity == "critical")
    assert "se agota en 5 días" in alert.message
    dormant_alert = next(alert for alert in report.alerts if alert.severity == "warning")
    assert dormant_alert.product_id in {"P-B", "P-C"}


def test_methodology_and_dates(report: DiagnosisReport) -> None:
    assert report.methodology.history_months == 4  # 120 days / 30.44
    assert report.methodology.sku_count == 4
    assert report.methodology.branch_count == 1
    assert report.methodology.mase is None  # no registry in the fixture
    assert report.date_range_start == "2026-08-01"
    assert report.date_range_end == "2026-11-28"
    assert report.business_name == "Ferretería Prueba"


def test_summary_headline(service: DiagnosisService) -> None:
    summary = service.summary(business_name="Ferretería Prueba")
    assert "Ferretería Prueba" in summary.headline
    assert "$600.00 MXN" in summary.headline
    assert summary.business_id == "BIZ-001"


def test_date_range_filter(service: DiagnosisService) -> None:
    report = service.report(date_start="2026-09-01", date_end="2026-09-30")
    assert report.date_range_start == "2026-09-01"
    assert report.date_range_end == "2026-09-30"
    assert report.methodology.history_months == 1


def test_invalid_date_range(service: DiagnosisService) -> None:
    with pytest.raises(DiagnosisDataError, match="posterior"):
        service.report(date_start="2026-10-01", date_end="2026-09-01")
    with pytest.raises(DiagnosisDataError, match="rango de fechas"):
        service.report(date_start="2027-01-01", date_end="2027-01-31")


def test_unknown_business_raises_tenant_not_found(service: DiagnosisService) -> None:
    """A valid id without an ingested panel is a 404, not a silent demo fallback."""
    with pytest.raises(TenantNotFound, match="no-such-tenant"):
        service.report(business_id="no-such-tenant", business_name="Otra")


def test_invalid_business_id_raises(service: DiagnosisService) -> None:
    for business_id in ("../evil", "..", "with space", "-dash-first", "a" * 65):
        with pytest.raises(InvalidBusinessId):
            service.report(business_id=business_id)


def test_demo_aliases_use_the_default_panel(service: DiagnosisService) -> None:
    for business_id in (None, "demo", "BIZ-001"):
        report = service.report(business_id=business_id, business_name="Otra")
        assert report.business_id == "BIZ-001"
        assert report.business_name == "Otra"


def test_unparseable_date_raises_invalid_date_range(service: DiagnosisService) -> None:
    with pytest.raises(InvalidDateRange, match="date_start"):
        service.report(date_start="2026-13-01")
    with pytest.raises(InvalidDateRange, match="date_end"):
        service.report(date_end="not-a-date")


def test_empty_panel_raises(tmp_path: Path) -> None:
    empty = DiagnosisService(data_dir=tmp_path)
    empty_dir = tmp_path / "processed"
    empty_dir.mkdir()
    (empty_dir / "demand_daily.csv").write_text("", encoding="utf-8")
    with pytest.raises(DiagnosisDataError):
        empty.report()


def test_missing_panel_raises(tmp_path: Path) -> None:
    with pytest.raises(DiagnosisDataError):
        DiagnosisService(data_dir=tmp_path).report()


def test_constants_match_documentation() -> None:
    """The thresholds are part of the documented KPI contract."""
    assert DEAD_STOCK_MAX_SALES == 3.0
    assert SAFETY_STOCK_DAYS == 7.0
    # The old fixed window is retired: risk is per series (lead + safety).
    assert not hasattr(service_module, "RISK_WINDOW_DAYS")


def _panel_rows(
    product_id: str = "P-X",
    branch_id: str = "B-01",
    units_sold: float = 2.0,
    stock: float = 10.0,
    lead_time_days: int = 5,
    days: int = 120,
) -> list[dict[str, object]]:
    """Minimal deterministic panel for KPI edge cases (one row per day)."""
    start = pd.Timestamp("2026-08-01")
    return [
        {
            "date": start + pd.Timedelta(days=day),
            "branch_id": branch_id,
            "product_id": product_id,
            "units_sold": units_sold,
            "stock_on_hand": stock,
            "unit_price_mxn": 10.0,
            "unit_cost_mxn": 4.0,
            "lead_time_days": lead_time_days,
        }
        for day in range(days)
    ]


def _write_panel(data_dir: Path, rows: list[dict[str, object]]) -> None:
    processed = data_dir / "processed"
    processed.mkdir(parents=True)
    pd.DataFrame(rows).to_csv(processed / "demand_daily.csv", index=False)


def test_critical_sku_count_counts_unique_products(tmp_path: Path) -> None:
    """Two branches of one critical product count as one SKU, not two series."""
    rows = _panel_rows(branch_id="B-01") + _panel_rows(branch_id="B-02")
    _write_panel(tmp_path / "data", rows)
    report = DiagnosisService(data_dir=tmp_path / "data").report()

    assert report.stockout_risk.critical_sku_count == 1
    # Both critical series contribute to the amount: 2 * 14 units * $10.
    assert report.stockout_risk.lost_sales_money.amount == pytest.approx(280.0)


def test_risk_window_follows_lead_time(tmp_path: Path) -> None:
    """A 21-day lead time is evaluated against 28 days of cover, not a fixed 15."""
    _write_panel(
        tmp_path / "data",
        _panel_rows(units_sold=1.0, stock=20.0, lead_time_days=21),
    )
    report = DiagnosisService(data_dir=tmp_path / "data").report()

    # cover 20 < 21 + 7 = 28 -> critical; deficit = 28 - 20 = 8 * $10.
    assert report.stockout_risk.critical_sku_count == 1
    assert report.stockout_risk.lost_sales_money.amount == pytest.approx(80.0)


def test_cover_below_one_day_reads_hoy(tmp_path: Path) -> None:
    """Cover under a day must say "hoy", never "0 días"."""
    _write_panel(tmp_path / "data", _panel_rows(stock=1.0))
    report = DiagnosisService(data_dir=tmp_path / "data").report()

    alert = next(alert for alert in report.alerts if alert.severity == "critical")
    assert "se agota hoy" in alert.message
    assert "se agotará hoy." in report.findings[0].detail
    assert "0 días" not in alert.message
    assert "Nivel de servicio: 95%" in report.findings[0].detail


def test_tenant_panel_is_used(dataset: SimpleNamespace) -> None:
    """An ingested tenant takes precedence over the default dataset."""
    tenant = dataset.data_dir / "tenants" / "shop-42"
    (tenant / "processed").mkdir(parents=True)
    (tenant / "raw").mkdir(parents=True)
    dataset.panel[dataset.panel["product_id"] == "P-A"].to_csv(
        tenant / "processed" / "demand_daily.csv", index=False
    )
    (tenant / "meta.json").write_text('{"business_name": "Tlapalería 42"}', encoding="utf-8")

    service = DiagnosisService(data_dir=dataset.data_dir, artifacts_dir=dataset.data_dir)
    report = service.report(business_id="shop-42")
    assert report.business_id == "shop-42"
    assert report.business_name == "Tlapalería 42"
    assert report.methodology.sku_count == 1
    assert report.stockout_risk.critical_sku_count == 1
