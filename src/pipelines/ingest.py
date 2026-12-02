"""CSV onboarding: mapped client file -> canonical tenant panel (M9).

The wizard in the frontend reads the client's CSV, lets them map their column
names to the canonical fields and posts the raw text plus the mapping to
``POST /api/v1/ingest``. This module is the server side of that flow:

1. parse the CSV text (stdlib ``csv``, BOM- and delimiter-tolerant);
2. apply the column mapping (required: date, product_id, branch_id,
   units_sold; optional: stock, prices, category, lead time, product name);
3. validate every row (Pydantic) and **skip** bad rows with a report instead
   of failing the whole upload;
4. aggregate rows to one row per (date, branch, product);
5. write the tenant panel under ``data/tenants/<business_id>/`` in the exact
   ``demand_daily`` column contract, so :class:`~src.diagnosis.service.DiagnosisService`
   can diagnose the tenant immediately — no retraining involved.

``business_id`` is validated against a strict pattern because it becomes a
directory name (path traversal guard).
"""

from __future__ import annotations

import csv
import json
import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator

from src.data_contracts.schemas import CSV_COLUMNS
from src.data_contracts.validation import BUSINESS_ID_PATTERN

#: Fields the user can map, and which of them are mandatory.
REQUIRED_FIELDS: tuple[str, ...] = ("date", "product_id", "branch_id", "units_sold")
OPTIONAL_FIELDS: tuple[str, ...] = (
    "stock_on_hand",
    "unit_price_mxn",
    "unit_cost_mxn",
    "category",
    "lead_time_days",
    "product_name",
)
MAPPABLE_FIELDS: tuple[str, ...] = REQUIRED_FIELDS + OPTIONAL_FIELDS

#: ``business_id`` becomes a directory name: allow only safe slug characters.
#: The pattern is shared with the diagnosis service and the HTTP layer.
#: Hard cap so a stray multi-GB upload fails fast instead of exhausting memory.
MAX_ROWS = 200_000
MAX_CSV_BYTES = 32 * 1024 * 1024

#: Defaults applied when the user does not map an optional field.
DEFAULT_UNIT = "pza"
DEFAULT_CATEGORY = "General"
DEFAULT_LEAD_TIME_DAYS = 7

_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d")


class IngestRow(BaseModel):
    """One validated canonical row (values already defaulted)."""

    date: date
    business_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    product_id: str = Field(min_length=1)
    category: str = Field(default=DEFAULT_CATEGORY, min_length=1)
    unit: str = Field(default=DEFAULT_UNIT, min_length=1)
    units_sold: float = Field(ge=0)
    unit_price_mxn: float = Field(default=0.0, ge=0)
    unit_cost_mxn: float = Field(default=0.0, ge=0)
    stock_on_hand: float = Field(default=0.0, ge=0)
    lead_time_days: int = Field(default=DEFAULT_LEAD_TIME_DAYS, ge=0, le=365)

    @field_validator("business_id", "branch_id", "product_id")
    @classmethod
    def _strip_ids(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("id vacío")
        return stripped


@dataclass(frozen=True)
class RowError:
    """A skipped row: 1-based source line and the reason."""

    line: int
    error: str


@dataclass(frozen=True)
class IngestResult:
    """Summary returned to the wizard (and echoed by the API)."""

    business_id: str
    business_name: str
    rows_received: int
    rows_ingested: int
    rows_skipped: int
    errors: list[RowError] = field(default_factory=list)
    product_count: int = 0
    branch_count: int = 0
    date_start: str = ""
    date_end: str = ""


class IngestError(ValueError):
    """Fatal problems with the request (mapping, headers, size, id)."""


def _parse_date(raw: str) -> date:
    """Parse a date cell with the common Mexican formats, ISO first."""
    text = raw.strip()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"fecha no válida: '{text}'")


def _parse_float(raw: str | None, default: float = 0.0) -> float:
    """Parse a number cell; blanks and missing columns fall back to ``default``."""
    if raw is None or not str(raw).strip():
        return default
    text = str(raw).strip().replace("$", "").replace(",", "")
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    try:
        value = float(text)
    except ValueError as exc:
        raise ValueError(f"número no válido: '{raw}'") from exc
    return -abs(value) if negative else value


def _parse_int(raw: str | None, default: int = DEFAULT_LEAD_TIME_DAYS) -> int:
    value = _parse_float(raw, float(default))
    return int(value)


def _clean_text(raw: str | None, default: str) -> str:
    if raw is None:
        return default
    stripped = str(raw).strip()
    return stripped or default


def _validate_mapping(mapping: dict[str, str | None], headers: list[str]) -> None:
    """The mapping must cover every required field and reference real columns."""
    normalized = {name.strip(): name.strip() for name in headers}
    for target in REQUIRED_FIELDS:
        source = (mapping.get(target) or "").strip()
        if not source:
            raise IngestError(f"Falta mapear el campo obligatorio '{target}'.")
        if source not in normalized:
            raise IngestError(f"La columna mapeada a '{target}' ('{source}') no existe en el CSV.")


def ingest_csv(
    csv_text: str,
    mapping: dict[str, str | None],
    business_id: str,
    business_name: str,
    data_dir: str | Path,
) -> IngestResult:
    """Convert a mapped CSV into a canonical tenant panel on disk.

    Raises :class:`IngestError` for fatal request problems (bad id, mapping,
    headers, size); row-level problems are skipped and reported in the result.
    """
    if not BUSINESS_ID_PATTERN.match(business_id):
        raise IngestError(
            "business_id solo puede tener letras, números, '-' y '_' (máx. 64 caracteres)."
        )
    if not business_name.strip():
        raise IngestError("business_name no puede estar vacío.")
    if len(csv_text.encode("utf-8")) > MAX_CSV_BYTES:
        raise IngestError(f"El CSV excede el límite de {MAX_CSV_BYTES // (1024 * 1024)} MB.")

    reader = csv.DictReader(csv_text.lstrip("\ufeff").splitlines())
    headers = [name.strip() for name in (reader.fieldnames or [])]
    if not headers:
        raise IngestError("El CSV no tiene encabezados.")
    _validate_mapping(mapping, headers)

    # Optional fields arrive as ``None`` when the wizard left them unmapped.
    source = {target: (mapping.get(target) or "").strip() for target in MAPPABLE_FIELDS}
    rows: list[IngestRow] = []
    errors: list[RowError] = []
    products: dict[str, str] = {}

    for index, record in enumerate(reader, start=2):  # line 1 is the header
        if len(rows) + len(errors) >= MAX_ROWS:
            raise IngestError(f"El CSV excede el límite de {MAX_ROWS} filas.")
        try:
            row = IngestRow(
                date=_parse_date(record.get(source["date"], "")),
                business_id=business_id,
                branch_id=_clean_text(record.get(source["branch_id"]), ""),
                product_id=_clean_text(record.get(source["product_id"]), ""),
                category=_clean_text(record.get(source["category"]), DEFAULT_CATEGORY),
                unit=DEFAULT_UNIT,
                units_sold=_parse_float(record.get(source["units_sold"])),
                unit_price_mxn=abs(_parse_float(record.get(source["unit_price_mxn"]))),
                unit_cost_mxn=abs(_parse_float(record.get(source["unit_cost_mxn"]))),
                stock_on_hand=_parse_float(record.get(source["stock_on_hand"])),
                lead_time_days=_parse_int(record.get(source["lead_time_days"])),
            )
        except ValueError as exc:
            message = str(exc).replace("'", "'")
            errors.append(RowError(line=index, error=message))
            continue
        rows.append(row)
        name = _clean_text(record.get(source["product_name"]), "")
        if name:
            products[row.product_id] = name

    if not rows:
        raise IngestError(
            "Ninguna fila del CSV es válida; revisa el mapeo de fechas y números. "
            f"Primeros errores: {'; '.join(f'{e.line}: {e.error}' for e in errors[:3])}"
        )

    aggregated = _aggregate(rows, business_id)
    panel_dir = _write_tenant(aggregated, products, business_id, business_name, data_dir)
    LOGGER.info("Ingested tenant %s into %s (%d rows)", business_id, panel_dir, len(aggregated))

    dates = sorted(row["date"] for row in aggregated)
    return IngestResult(
        business_id=business_id,
        business_name=business_name.strip(),
        rows_received=len(rows) + len(errors),
        rows_ingested=len(rows),
        rows_skipped=len(errors),
        errors=errors[:50],
        product_count=len({row["product_id"] for row in aggregated}),
        branch_count=len({row["branch_id"] for row in aggregated}),
        date_start=dates[0],
        date_end=dates[-1],
    )


def _aggregate(rows: list[IngestRow], business_id: str) -> list[dict[str, Any]]:
    """Collapse validated rows to one row per (date, branch, product).

    Sale events repeat a date/branch/product key (one row per ticket line),
    so units/prices are summed and stock takes the last observed value of the
    day; prices fall back to the last non-zero seen for the key.
    """
    grouped: dict[tuple[date, str, str], dict[str, Any]] = {}
    for row in sorted(rows, key=lambda r: (r.date, r.branch_id, r.product_id)):
        key = (row.date, row.branch_id, row.product_id)
        if key not in grouped:
            grouped[key] = {
                "date": row.date.isoformat(),
                "business_id": business_id,
                "branch_id": row.branch_id,
                "product_id": row.product_id,
                "category": row.category,
                "unit": row.unit,
                "units_sold": row.units_sold,
                "revenue_mxn": row.units_sold * row.unit_price_mxn,
                "cost_mxn": row.units_sold * row.unit_cost_mxn,
                "cancelled_units": 0.0,
                "pending_units": 0.0,
                "stock_on_hand": row.stock_on_hand,
                "stockout_flag": 1 if (row.stock_on_hand <= 0 and row.units_sold > 0) else 0,
                "promo": 0,
                "unit_price_mxn": row.unit_price_mxn,
                "unit_cost_mxn": row.unit_cost_mxn,
                "lead_time_days": row.lead_time_days,
            }
            continue
        day = grouped[key]
        day["units_sold"] += row.units_sold
        day["revenue_mxn"] += row.units_sold * row.unit_price_mxn
        day["cost_mxn"] += row.units_sold * row.unit_cost_mxn
        day["stock_on_hand"] = row.stock_on_hand or day["stock_on_hand"]
        if row.unit_price_mxn:
            day["unit_price_mxn"] = row.unit_price_mxn
        if row.unit_cost_mxn:
            day["unit_cost_mxn"] = row.unit_cost_mxn
        if row.stock_on_hand <= 0 and row.units_sold > 0:
            day["stockout_flag"] = 1
    return sorted(grouped.values(), key=lambda r: (r["date"], r["branch_id"], r["product_id"]))


def _write_tenant(
    aggregated: list[dict[str, Any]],
    products: dict[str, str],
    business_id: str,
    business_name: str,
    data_dir: str | Path,
) -> Path:
    """Persist the tenant panel, product names and metadata."""
    tenant = Path(data_dir) / "tenants" / business_id
    processed = tenant / "processed"
    processed.mkdir(parents=True, exist_ok=True)

    columns = CSV_COLUMNS["demand_daily"]
    with (processed / "demand_daily.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(columns))
        writer.writeheader()
        writer.writerows(aggregated)

    if products:
        raw = tenant / "raw"
        raw.mkdir(exist_ok=True)
        with (raw / "products.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["product_id", "name"])
            writer.writeheader()
            writer.writerows(
                {"product_id": pid, "name": name} for pid, name in sorted(products.items())
            )

    (tenant / "meta.json").write_text(
        json.dumps(
            {"business_id": business_id, "business_name": business_name}, ensure_ascii=False
        ),
        encoding="utf-8",
    )
    return tenant


LOGGER = logging.getLogger(__name__)
