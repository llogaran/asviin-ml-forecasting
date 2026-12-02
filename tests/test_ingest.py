"""Unit tests for the CSV onboarding module (M9).

Exercises ``ingest_csv`` directly (no HTTP, no model) so the mapping, row
validation, aggregation and tenant writing rules are pinned down at the unit
level; the endpoint integration is covered by ``test_api_v1.py``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from src.pipelines.ingest import (
    BUSINESS_ID_PATTERN,
    DEFAULT_LEAD_TIME_DAYS,
    IngestError,
    ingest_csv,
)

CSV_TEXT = """Fecha,Sucursal,SKU,Producto,Cantidad,Precio,Existencia,Costo,Categoria,Entrega
01/09/2026,CENTRO,SKU-1,Martillo,2,10.0,10,4.0,Herramientas,5
01/09/2026,CENTRO,SKU-1,Martillo,3,10.0,10,4.0,Herramientas,5
02/09/2026,CENTRO,SKU-2,Llave,1,5.5,100,4.0,Herramientas,5
03/09/2026,NORTE,SKU-1,Martillo,2,10.0,4,4.0,Herramientas,5
04/09/2026,NORTE,SKU-9,Clavo roto,no-numero,5,0,1,2,3
05/09/2026,NORTE,SKU-2,Llave,1,5.5,2,4.0,Herramientas,5
"""

FULL_MAPPING = {
    "date": "Fecha",
    "branch_id": "Sucursal",
    "product_id": "SKU",
    "product_name": "Producto",
    "units_sold": "Cantidad",
    "unit_price_mxn": "Precio",
    "stock_on_hand": "Existencia",
    "unit_cost_mxn": "Costo",
    "category": "Categoria",
    "lead_time_days": "Entrega",
}

MINIMAL_MAPPING = {
    "date": "Fecha",
    "branch_id": "Sucursal",
    "product_id": "SKU",
    "units_sold": "Cantidad",
}


def _ingest(
    tmp_path: Path,
    csv_text: str = CSV_TEXT,
    mapping: dict[str, str] | None = None,
    business_id: str = "tienda-1",
    business_name: str = "Tlapalería Uno",
) -> object:
    return ingest_csv(
        csv_text=csv_text,
        mapping=mapping or FULL_MAPPING,
        business_id=business_id,
        business_name=business_name,
        data_dir=tmp_path,
    )


def test_happy_path_aggregates_and_writes_tenant(tmp_path: Path) -> None:
    result = _ingest(tmp_path)
    assert result.rows_ingested == 5
    assert result.rows_skipped == 1
    assert result.rows_received == 6
    assert result.product_count == 2
    assert result.branch_count == 2
    assert result.date_start == "2026-09-01"
    assert result.date_end == "2026-09-05"
    assert result.errors[0].line == 6

    panel = (tmp_path / "tenants" / "tienda-1" / "processed" / "demand_daily.csv").read_text()
    # The two SKU-1 rows on 01/09 collapse into one aggregated day (2+3=5 units).
    assert "2026-09-01,tienda-1,CENTRO,SKU-1,Herramientas,pza,5.0" in panel
    meta = json.loads((tmp_path / "tenants" / "tienda-1" / "meta.json").read_text())
    assert meta == {"business_id": "tienda-1", "business_name": "Tlapalería Uno"}
    products = (tmp_path / "tenants" / "tienda-1" / "raw" / "products.csv").read_text()
    assert "SKU-1,Martillo" in products


def test_minimal_mapping_uses_defaults(tmp_path: Path) -> None:
    result = _ingest(tmp_path, mapping=MINIMAL_MAPPING)
    assert result.rows_ingested == 5
    panel = (tmp_path / "tenants" / "tienda-1" / "processed" / "demand_daily.csv").read_text()
    assert ",General,pza," in panel  # default category and unit
    assert f",{DEFAULT_LEAD_TIME_DAYS}," in panel  # default lead time


def test_bom_and_iso_dates_are_accepted(tmp_path: Path) -> None:
    csv_text = "Fecha,Sucursal,SKU,Cantidad\n2026-09-01,CENTRO,X-1,2"
    result = _ingest(tmp_path, csv_text="\ufeff" + csv_text)
    assert result.rows_ingested == 1
    assert result.date_start == "2026-09-01"


def test_business_id_is_validated(tmp_path: Path) -> None:
    with pytest.raises(IngestError, match="business_id"):
        _ingest(tmp_path, business_id="../escape")
    with pytest.raises(IngestError, match="business_id"):
        _ingest(tmp_path, business_id="")


def test_missing_required_mapping_field(tmp_path: Path) -> None:
    with pytest.raises(IngestError, match="obligatorio 'date'"):
        _ingest(tmp_path, mapping={k: v for k, v in MINIMAL_MAPPING.items() if k != "date"})


def test_mapped_column_must_exist(tmp_path: Path) -> None:
    with pytest.raises(IngestError, match="no existe en el CSV"):
        _ingest(tmp_path, mapping={**MINIMAL_MAPPING, "date": "NoExiste"})


def test_garbage_header_row_fails_in_mapping(tmp_path: Path) -> None:
    # "1,2,3" becomes the header row, so the mapped columns do not exist.
    with pytest.raises(IngestError, match="no existe en el CSV"):
        _ingest(tmp_path, csv_text="1,2,3\n4,5,6")

    # A truly empty CSV has no headers at all.
    with pytest.raises(IngestError, match="encabezados"):
        _ingest(tmp_path, csv_text="\n\n")


def test_all_rows_invalid_fails_with_details(tmp_path: Path) -> None:
    with pytest.raises(IngestError, match="Ninguna fila"):
        _ingest(tmp_path, csv_text="Fecha,Sucursal,SKU,Cantidad\nno,es,una,fecha")


def test_negative_units_are_skipped_not_fatal(tmp_path: Path) -> None:
    csv_text = "Fecha,Sucursal,SKU,Cantidad\n01/09/2026,C,X,-5\n01/09/2026,C,X,5"
    result = _ingest(tmp_path, csv_text=csv_text, mapping=MINIMAL_MAPPING)
    assert result.rows_ingested == 1
    assert result.rows_skipped == 1


def test_business_name_must_be_non_empty(tmp_path: Path) -> None:
    with pytest.raises(IngestError, match="business_name"):
        _ingest(tmp_path, business_name="   ")


def test_business_id_pattern() -> None:
    assert BUSINESS_ID_PATTERN.match("tienda-1")
    assert BUSINESS_ID_PATTERN.match("A_2026")
    assert not BUSINESS_ID_PATTERN.match("-nope")
    assert not BUSINESS_ID_PATTERN.match("../x")
    assert not BUSINESS_ID_PATTERN.match("a" * 65)


def test_prices_from_blanks_default_to_zero(tmp_path: Path) -> None:
    csv_text = "Fecha,Sucursal,SKU,Cantidad\n01/09/2026,C,X,5"
    _ingest(tmp_path, csv_text=csv_text, mapping=MINIMAL_MAPPING)
    panel = (tmp_path / "tenants" / "tienda-1" / "processed" / "demand_daily.csv").read_text()
    # Unmapped price/cost columns default to 0.0.
    assert "5.0,0.0,0.0" in panel
