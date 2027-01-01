"""Pydantic schemas for the inventory health diagnosis (M9.1).

These models are shared by the diagnosis service, the ``/api/v1/diagnosis/*``
endpoints and the PDF generator, so the API contract, the business rules and
the report layout can never drift apart. Every field is Spanish-first: these
strings end up in the executive PDF and in the dashboard UI.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

#: How many decimal places the monetary KPIs carry.
MONEY_DECIMALS = 2


class Money(BaseModel):
    """A monetary value in MXN with a pre-formatted display string.

    ``amount`` is the raw number (for charts/tests); ``formatted`` follows the
    es-MX convention used across the product: thousands comma, two decimals,
    ``$`` prefix and ``MXN`` suffix, e.g. ``$1,234.56 MXN``.
    """

    model_config = ConfigDict(frozen=True)

    amount: float = Field(ge=0)
    formatted: str = Field(min_length=1)


class KpiDormantCapital(BaseModel):
    """Capital dormido: stock sin rotación suficiente en el último trimestre."""

    money: Money
    sku_count: int = Field(ge=0)
    description: str = Field(min_length=1)


class KpiStockoutRisk(BaseModel):
    """Riesgo de quiebre: SKUs cuya cobertura no alcanza lead time + seguridad."""

    critical_sku_count: int = Field(ge=0)
    lost_sales_money: Money
    description: str = Field(min_length=1)


class KpiRecoverableSales(BaseModel):
    """Ventas recuperables: demanda proyectada 30d que el stock actual no cubre."""

    money: Money
    sku_count: int = Field(ge=0)
    description: str = Field(min_length=1)


class DiagnosisAlert(BaseModel):
    """One dashboard alert: severity, human message and the SKU behind it."""

    model_config = ConfigDict(frozen=True)

    severity: str = Field(pattern="^(info|warning|critical)$")
    message: str = Field(min_length=1)
    product_id: str | None = None
    branch_id: str | None = None


class DiagnosisRecommendation(BaseModel):
    """One row of the "reabastecer esta semana" table."""

    model_config = ConfigDict(frozen=True)

    product_id: str = Field(min_length=1)
    product_name: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    # Unidades/piezas: siempre enteras (se redondean hacia arriba al calcular).
    suggested_units: int = Field(gt=0)
    confidence_pct: int = Field(ge=0, le=100)
    days_of_cover: float | None = None
    unit_price_mxn: float = Field(ge=0)


class DiagnosisFinding(BaseModel):
    """One of the three "top hallazgos" of the one-page PDF."""

    model_config = ConfigDict(frozen=True)

    order: int = Field(ge=1)
    title: str = Field(min_length=1)
    detail: str = Field(min_length=1)


class MethodologySummary(BaseModel):
    """Footer line of the PDF: what was analysed and how it was evaluated."""

    model_config = ConfigDict(frozen=True)

    history_months: int = Field(gt=0)
    sku_count: int = Field(gt=0)
    branch_count: int = Field(gt=0)
    mase: float | None = None


class DiagnosisReport(BaseModel):
    """Full diagnosis result for one business."""

    business_id: str = Field(min_length=1)
    business_name: str = Field(min_length=1)
    generated_at: str = Field(min_length=1)
    date_range_start: str = Field(min_length=1)
    date_range_end: str = Field(min_length=1)

    dormant_capital: KpiDormantCapital
    stockout_risk: KpiStockoutRisk
    recoverable_sales: KpiRecoverableSales

    alerts: list[DiagnosisAlert] = Field(default_factory=list)
    recommendations: list[DiagnosisRecommendation] = Field(default_factory=list)
    findings: list[DiagnosisFinding] = Field(default_factory=list)
    methodology: MethodologySummary


class DiagnosisSummaryResponse(DiagnosisReport):
    """Report plus a "how to read this" hint for the dashboard header."""

    headline: str = Field(min_length=1)


def format_money(amount: float) -> str:
    """Format an MXN amount in the es-MX style used across the product."""
    return f"${amount:,.{MONEY_DECIMALS}f} MXN"


def build_money(amount: float) -> Money:
    """Build a :class:`Money` with the standard es-MX display string."""
    return Money(
        amount=round(max(0.0, float(amount)), MONEY_DECIMALS), formatted=format_money(amount)
    )
