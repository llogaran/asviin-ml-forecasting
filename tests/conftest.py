"""Shared fixtures for the M9.1 diagnosis tests.

A hand-crafted daily panel with known numbers is used instead of the synthetic
generator so the KPI formulas can be verified to the peso: one healthy series,
one slow-moving series (dormant by cover), one dead series (dormant by sales)
and one comfortable series.
"""

from __future__ import annotations

from types import SimpleNamespace

import pandas as pd
import pytest

N_DAYS = 120


def _panel_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for day in range(N_DAYS):
        date = pd.Timestamp("2026-08-01") + pd.Timedelta(days=day)
        common: dict[str, object] = {"date": date, "business_id": "BIZ-001", "branch_id": "B-01"}
        # A: 2 units/day, stock 10 -> 5 days of cover (critical, recoverable).
        rows.append(
            {
                **common,
                "product_id": "P-A",
                "category": "Herramientas",
                "unit": "pza",
                "units_sold": 2.0,
                "revenue_mxn": 20.0,
                "cost_mxn": 8.0,
                "cancelled_units": 0.0,
                "pending_units": 0.0,
                "stock_on_hand": 10.0,
                "stockout_flag": 1 if day >= N_DAYS - 2 else 0,
                "promo": 0,
                "unit_price_mxn": 10.0,
                "unit_cost_mxn": 4.0,
                "lead_time_days": 5,
                "demand_pattern": "smooth",
                "abc_class": "A",
            }
        )
        # B: 0.1 units/day, stock 100 -> 1000 days of cover (slow-moving).
        rows.append(
            {
                **common,
                "product_id": "P-B",
                "category": "Herramientas",
                "unit": "pza",
                "units_sold": 0.1,
                "revenue_mxn": 0.5,
                "cost_mxn": 0.4,
                "cancelled_units": 0.0,
                "pending_units": 0.0,
                "stock_on_hand": 100.0,
                "stockout_flag": 0,
                "promo": 0,
                "unit_price_mxn": 5.0,
                "unit_cost_mxn": 4.0,
                "lead_time_days": 5,
                "demand_pattern": "lumpy",
                "abc_class": "C",
            }
        )
        # C: no sales at all -> dead stock.
        rows.append(
            {
                **common,
                "product_id": "P-C",
                "category": "Herramientas",
                "unit": "pza",
                "units_sold": 0.0,
                "revenue_mxn": 0.0,
                "cost_mxn": 0.0,
                "cancelled_units": 0.0,
                "pending_units": 0.0,
                "stock_on_hand": 20.0,
                "stockout_flag": 0,
                "promo": 0,
                "unit_price_mxn": 10.0,
                "unit_cost_mxn": 10.0,
                "lead_time_days": 5,
                "demand_pattern": "lumpy",
                "abc_class": "C",
            }
        )
        # D: 3 units/day, stock 200 -> healthy.
        rows.append(
            {
                **common,
                "product_id": "P-D",
                "category": "Herramientas",
                "unit": "pza",
                "units_sold": 3.0,
                "revenue_mxn": 60.0,
                "cost_mxn": 30.0,
                "cancelled_units": 0.0,
                "pending_units": 0.0,
                "stock_on_hand": 200.0,
                "stockout_flag": 0,
                "promo": 0,
                "unit_price_mxn": 20.0,
                "unit_cost_mxn": 10.0,
                "lead_time_days": 5,
                "demand_pattern": "smooth",
                "abc_class": "B",
            }
        )
    return rows


@pytest.fixture(scope="module")
def dataset(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    """A data directory with a deterministic 4-SKU panel and product names."""
    root = tmp_path_factory.mktemp("diagnosis")
    data_dir = root / "data"
    processed = data_dir / "processed"
    processed.mkdir(parents=True)
    panel = pd.DataFrame(_panel_rows())
    panel.to_csv(processed / "demand_daily.csv", index=False)
    raw = data_dir / "raw"
    raw.mkdir()
    pd.DataFrame(
        {
            "product_id": ["P-A", "P-B", "P-C", "P-D"],
            "name": ["Martillo", "Llave lenta", "Producto muerto", "Clavo"],
        }
    ).to_csv(raw / "products.csv", index=False)
    return SimpleNamespace(data_dir=data_dir, panel=panel)
