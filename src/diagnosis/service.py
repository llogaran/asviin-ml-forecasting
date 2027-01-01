"""Inventory health diagnosis computation (M9.1).

Turns the canonical daily demand panel into the three executive KPIs of the
one-page PDF, the dashboard alerts and the weekly replenishment table. The
formulas are intentionally simple and model-free (see ``docs/DATA_CONTRACT.md``
for the business interpretation):

* **Capital dormido**: stock x costo unitario of every SKU that is slow-moving:
  either it sold less than :data:`DEAD_STOCK_MAX_SALES` units in the last 90
  days (roughly "less than one sale every 30 days") or its stock cover exceeds
  :data:`SLOW_MOVING_COVER_DAYS` days (inventory that would take over six
  months to sell at the current pace).
* **Riesgo de quiebre**: SKUs whose stock cover (stock / mean daily demand of
  the last 30 days) is below their own risk window, ``lead_time_days +
  SAFETY_STOCK_DAYS``; the KPI also prices the units those SKUs would fail to
  sell inside that per-series window.
* **Ventas recuperables**: sum of max(0, 30-day projected demand - stock) x
  price, counting only SKUs whose projection exceeds the available stock. The
  projection is a 70/30 blend of the 30-day and 7-day moving averages so a
  recent trend moves the number without chasing noise.

The service reads either the default dataset (``data/processed``) or a tenant
panel produced by ``POST /api/v1/ingest`` (``data/tenants/<id>/processed``),
which is what makes the CSV-onboarding flow produce a diagnosis instantly,
without retraining anything.
"""

from __future__ import annotations

import json
import logging
import math
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from src.config import get_settings
from src.data_contracts.validation import BUSINESS_ID_PATTERN

from .models import (
    DiagnosisAlert,
    DiagnosisFinding,
    DiagnosisRecommendation,
    DiagnosisReport,
    DiagnosisSummaryResponse,
    KpiDormantCapital,
    KpiRecoverableSales,
    KpiStockoutRisk,
    MethodologySummary,
    build_money,
    format_money,
)

LOGGER = logging.getLogger(__name__)

MEXICO_TZ = ZoneInfo("America/Mexico_City")

#: Default diagnosis window: the last 12 months; the forecasting pipeline keeps
#: its own 36-month history. 12 months is enough for 7/30/90-day diagnostics and
#: lowers the data burden for a first client.
DIAGNOSIS_HISTORY_DAYS = 364
#: Dead-stock window and threshold: < 3 sales in 90 days ~ < 1 sale every 30 days.
DEAD_STOCK_WINDOW_DAYS = 90
DEAD_STOCK_MAX_SALES = 3.0
#: Slow-moving cover: stock that would take more than six months to sell.
SLOW_MOVING_COVER_DAYS = 180.0
#: Safety stock (days of demand) added on top of each series' lead time.
#: The stockout risk window is ``lead_time_days + SAFETY_STOCK_DAYS``, not a
#: fixed global number of days.
SAFETY_STOCK_DAYS = 7.0
#: Demand projection: 30-day horizon, 70% month average + 30% week average.
PROJECTION_HORIZON_DAYS = 30
PROJECTION_LONG_WEIGHT = 0.7
PROJECTION_RECENT_WEIGHT = 0.3
#: Replenishment suggestions cover lead time + safety stock + one extra week.
SUGGESTION_EXTRA_DAYS = 7.0
#: Confidence model: 50% base + up to 45% weekly regularity (last 8 weeks).
CONFIDENCE_BASE = 50.0
CONFIDENCE_REGULARITY_WEIGHT = 45.0
REGULARITY_WEEKS = 8
#: Weekend uplift that counts as a detected seasonality pattern.
WEEKEND_UPLIFT_THRESHOLD = 0.10
#: Monthly change that counts as a detected trend.
TREND_THRESHOLD = 0.10
#: Number of rows in the executive tables.
TOP_RECOMMENDATIONS = 5
TOP_ALERTS = 5

DEFAULT_BUSINESS_NAME = "Ferretería Demo"
DEFAULT_BUSINESS_ID = "BIZ-001"
#: Ids that always mean "use the bundled demo panel" (no tenant lookup).
DEFAULT_BUSINESS_ALIASES = frozenset({"demo", DEFAULT_BUSINESS_ID})

TENANT_DIR_TEMPLATE = "tenants/{business_id}"
TENANT_PANEL = Path("processed") / "demand_daily.csv"
TENANT_META = "meta.json"
TENANT_PRODUCTS = Path("raw") / "products.csv"
REGISTRY_METRICS_PATH = Path("models") / "registry.json"


def _now_iso() -> str:
    """Current timestamp in Mexico City, second precision."""
    return datetime.now(MEXICO_TZ).replace(microsecond=0).isoformat()


class DiagnosisDataError(RuntimeError):
    """Raised when there is no usable panel for the requested business."""


class InvalidBusinessId(ValueError):
    """Raised when a business id violates the shared slug contract (HTTP 422)."""


class TenantNotFound(LookupError):
    """Raised when the id is valid but no ingested tenant panel exists (HTTP 404)."""


class InvalidDateRange(ValueError):
    """Raised when ``date_start``/``date_end`` cannot be parsed as dates (HTTP 422)."""


def _parse_date(value: str, field_name: str) -> pd.Timestamp:
    """Parse one analysis-window bound, mapping parser failures to ``InvalidDateRange``."""
    try:
        parsed = pd.Timestamp(value)
    except (ValueError, TypeError) as exc:
        raise InvalidDateRange(f"{field_name} no es una fecha válida: '{value}'.") from exc
    if pd.isna(parsed):
        raise InvalidDateRange(f"{field_name} no es una fecha válida: '{value}'.")
    return parsed


def _window_mean(group: pd.DataFrame, days: int) -> float:
    """Mean daily units sold over the last ``days`` days of a series."""
    tail = group.tail(days)
    return float(tail["units_sold"].mean()) if len(tail) else 0.0


class DiagnosisService:
    """Compute :class:`DiagnosisReport` objects from the daily demand panel."""

    def __init__(
        self, data_dir: str | Path | None = None, artifacts_dir: str | Path | None = None
    ) -> None:
        settings = get_settings()
        self.data_dir = Path(data_dir) if data_dir is not None else settings.data_dir
        self.artifacts_dir = (
            Path(artifacts_dir) if artifacts_dir is not None else settings.artifacts_dir
        )

    # ------------------------------------------------------------------ loading
    def _tenant_dir(self, business_id: str) -> Path:
        return self.data_dir / TENANT_DIR_TEMPLATE.format(business_id=business_id)

    def _resolve_business(self, business_id: str | None) -> tuple[str, Path]:
        """Return ``(business_id, panel_dir)`` for a tenant or the default panel.

        Absent, ``demo`` and ``BIZ-001`` select the bundled default dataset. Any
        other id must match :data:`BUSINESS_ID_PATTERN` (else
        :class:`InvalidBusinessId`) and must have an ingested panel on disk (else
        :class:`TenantNotFound`): there is no silent fallback, so a typo in the
        tenant id never masquerades as a valid diagnosis.
        """
        if not business_id or business_id in DEFAULT_BUSINESS_ALIASES:
            return DEFAULT_BUSINESS_ID, self.data_dir
        if not BUSINESS_ID_PATTERN.fullmatch(business_id):
            raise InvalidBusinessId(
                "business_id inválido: solo letras, números, '-' y '_' "
                "(máx. 64 caracteres)."
            )
        tenant = self._tenant_dir(business_id)
        if (tenant / TENANT_PANEL).is_file():
            return business_id, tenant
        raise TenantNotFound(f"Tenant no encontrado: '{business_id}'.")

    def _load_panel(self, panel_dir: Path) -> pd.DataFrame:
        path = panel_dir / TENANT_PANEL
        try:
            frame = pd.read_csv(path)
        except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
            raise DiagnosisDataError(f"No se pudo leer el panel de datos ({path}): {exc}") from exc
        if frame.empty:
            raise DiagnosisDataError(f"El panel de datos está vacío: {path}")
        frame["date"] = pd.to_datetime(frame["date"], errors="coerce")
        frame = frame.dropna(subset=["date"])
        if frame.empty:
            raise DiagnosisDataError(f"El panel {path} no contiene fechas válidas")
        for column in ("units_sold", "stock_on_hand", "unit_price_mxn", "unit_cost_mxn"):
            if column not in frame.columns:
                frame[column] = 0.0
            frame[column] = pd.to_numeric(frame[column], errors="coerce").fillna(0.0)
        if "stockout_flag" not in frame.columns:
            frame["stockout_flag"] = 0
        frame["stockout_flag"] = (
            pd.to_numeric(frame["stockout_flag"], errors="coerce").fillna(0).clip(0, 1)
        )
        if "lead_time_days" not in frame.columns:
            frame["lead_time_days"] = 0
        frame["lead_time_days"] = (
            pd.to_numeric(frame["lead_time_days"], errors="coerce").fillna(0).clip(lower=0)
        )
        for column in ("product_id", "branch_id"):
            if column not in frame.columns:
                raise DiagnosisDataError(f"El panel {path} no tiene la columna {column}")
            frame[column] = frame[column].astype(str)
        return frame.sort_values("date", kind="stable").reset_index(drop=True)

    def _load_product_names(self, panel_dir: Path) -> dict[str, str]:
        path = panel_dir / TENANT_PRODUCTS
        if not path.is_file():
            return {}
        try:
            master = pd.read_csv(path)
        except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError):
            return {}
        if "product_id" not in master.columns or "name" not in master.columns:
            return {}
        return {
            str(row["product_id"]): str(row["name"])
            for _, row in master.iterrows()
            if pd.notna(row["name"])
        }

    def _business_name(self, panel_dir: Path, override: str | None) -> str:
        if override:
            return override
        meta_path = panel_dir / TENANT_META
        if meta_path.is_file() and panel_dir != self.data_dir:
            try:
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                name = str(meta.get("business_name") or "").strip()
                if name:
                    return name
            except (OSError, json.JSONDecodeError):
                LOGGER.warning("Ignoring unreadable tenant metadata %s", meta_path)
        return DEFAULT_BUSINESS_NAME

    def _registry_mase(self) -> float | None:
        """Read the champion model's walk-forward MASE, when artifacts exist."""
        path = self.artifacts_dir / REGISTRY_METRICS_PATH
        if not path.is_file():
            return None
        try:
            registry = json.loads(path.read_text(encoding="utf-8"))
            entry = registry.get("models", {}).get("xgboost_global", {})
            value = entry.get("metrics", {}).get("mase")
        except (OSError, json.JSONDecodeError):
            return None
        return float(value) if value is not None else None

    # ------------------------------------------------------------- per-series
    def _series_metrics(
        self, panel: pd.DataFrame, end_date: pd.Timestamp, names: dict[str, str]
    ) -> pd.DataFrame:
        """One row per (branch, product) with stock, demand and risk metrics."""
        rows: list[dict[str, Any]] = []
        for (branch_id, product_id), group in panel.groupby(["branch_id", "product_id"], sort=True):
            group = group.sort_values("date", kind="stable")
            last = group.iloc[-1]
            stock = max(0.0, float(last["stock_on_hand"]))
            price = max(0.0, float(last["unit_price_mxn"]))
            cost = max(0.0, float(last["unit_cost_mxn"]))
            lead_time = max(0.0, float(last["lead_time_days"]))

            window_90 = group[group["date"] > end_date - pd.Timedelta(days=DEAD_STOCK_WINDOW_DAYS)]
            units_90d = float(window_90["units_sold"].sum())
            mean_30 = _window_mean(group, 30)
            mean_7 = _window_mean(group, 7)

            sales = group[group["units_sold"] > 0]
            days_since_sale = (
                (end_date - pd.Timestamp(sales["date"].iloc[-1])).days if len(sales) else None
            )
            regularity = _weekly_regularity(group, end_date)

            risk_days = lead_time + SAFETY_STOCK_DAYS
            cover = stock / mean_30 if mean_30 > 0 else None
            critical = cover is not None and cover < risk_days
            dormant = units_90d < DEAD_STOCK_MAX_SALES or (
                cover is not None and cover > SLOW_MOVING_COVER_DAYS
            )
            deficit_risk = max(0.0, mean_30 * risk_days - stock) if critical else 0.0
            projection = PROJECTION_HORIZON_DAYS * (
                PROJECTION_LONG_WEIGHT * mean_30 + PROJECTION_RECENT_WEIGHT * mean_7
            )
            # "Recuperable" is the demand lost on observed stockout days in the
            # last 30 days, capped at the projected demand. It is NOT the normal
            # 30-day replenishment need (projection - stock): that number is a
            # purchasing requirement and would be much larger than the revenue
            # at risk, which made the KPI incoherent for a finance audience.
            stockout_days_30 = float(group.tail(30)["stockout_flag"].sum())
            recoverable_units = (
                min(projection, stockout_days_30 * mean_30) if mean_30 > 0 else 0.0
            )
            suggestion_days = lead_time + SAFETY_STOCK_DAYS + SUGGESTION_EXTRA_DAYS
            suggested = max(0.0, mean_30 * suggestion_days - stock) if critical else 0.0

            rows.append(
                {
                    "branch_id": branch_id,
                    "product_id": product_id,
                    "product_name": names.get(product_id, str(product_id)),
                    "stock": stock,
                    "price": price,
                    "cost": cost,
                    "lead_time_days": lead_time,
                    "units_90d": units_90d,
                    "mean_30": mean_30,
                    "days_since_sale": days_since_sale,
                    "regularity": regularity,
                    "days_of_cover": cover,
                    "critical": bool(critical),
                    "deficit_risk": deficit_risk,
                    "lost_value": deficit_risk * price,
                    "projection_30d": projection,
                    "stockout_days_30": stockout_days_30,
                    "recoverable_units": recoverable_units,
                    "recoverable_value": recoverable_units * price
                    if recoverable_units > 0
                    else 0.0,
                    "dormant": dormant,
                    "dormant_value": stock * cost if dormant else 0.0,
                    "suggested_units": suggested,
                    "confidence_pct": int(
                        round(
                            min(
                                95.0,
                                CONFIDENCE_BASE + CONFIDENCE_REGULARITY_WEIGHT * regularity,
                            )
                        )
                    ),
                }
            )
        return pd.DataFrame(rows)

    # -------------------------------------------------------------- patterns
    def _weekend_uplift(self, panel: pd.DataFrame, end_date: pd.Timestamp) -> float | None:
        """Weekend vs weekday mean daily units over the last 90 days, minus 1."""
        window = panel[panel["date"] > end_date - pd.Timedelta(days=DEAD_STOCK_WINDOW_DAYS)]
        if window.empty:
            return None
        daily = window.groupby("date")["units_sold"].sum()
        weekday = daily[daily.index.dayofweek < 5]
        weekend = daily[daily.index.dayofweek >= 5]
        if weekday.empty or weekend.empty or float(weekday.mean()) <= 0:
            return None
        return float(weekend.mean()) / float(weekday.mean()) - 1.0

    def _monthly_trend(self, panel: pd.DataFrame, end_date: pd.Timestamp) -> float | None:
        """Change of mean daily units, last 30 days vs the previous 30."""
        recent = panel[panel["date"] > end_date - pd.Timedelta(days=30)]
        previous = panel[
            (panel["date"] > end_date - pd.Timedelta(days=60))
            & (panel["date"] <= end_date - pd.Timedelta(days=30))
        ]
        if recent.empty or previous.empty:
            return None
        recent_mean = float(recent.groupby("date")["units_sold"].sum().mean())
        previous_mean = float(previous.groupby("date")["units_sold"].sum().mean())
        if previous_mean <= 0:
            return None
        return recent_mean / previous_mean - 1.0

    # ------------------------------------------------------------------ report
    def report(
        self,
        business_id: str | None = None,
        business_name: str | None = None,
        date_start: str | None = None,
        date_end: str | None = None,
    ) -> DiagnosisReport:
        """Build the full diagnosis for a business (tenant or default panel)."""
        resolved_id, panel_dir = self._resolve_business(business_id)
        panel = self._load_panel(panel_dir)
        end_ts = _parse_date(date_end, "date_end") if date_end else panel["date"].max()
        if date_start:
            start_ts = _parse_date(date_start, "date_start")
        else:
            # The diagnosis is intentionally a 12-month analysis; the model
            # pipeline can use a longer history, but the first client should not
            # be asked for 36 months just to receive a one-page diagnosis.
            start_ts = max(
                panel["date"].min(), pd.Timestamp(end_ts) - pd.Timedelta(days=DIAGNOSIS_HISTORY_DAYS)
            )
        if end_ts < start_ts:
            raise DiagnosisDataError("date_end debe ser posterior a date_start")
        panel = panel[(panel["date"] >= start_ts) & (panel["date"] <= end_ts)]
        if panel.empty:
            raise DiagnosisDataError(
                "El rango de fechas no contiene datos; revisa date_start/date_end."
            )
        end_date = pd.Timestamp(end_ts)

        names = self._load_product_names(panel_dir)
        metrics = self._series_metrics(panel, end_date, names)

        dormant_value = float(metrics["dormant_value"].sum())
        critical = metrics[metrics["critical"]].copy()
        lost_value = float(metrics["lost_value"].sum())
        recoverable_value = float(metrics["recoverable_value"].sum())

        report = DiagnosisReport(
            business_id=resolved_id,
            business_name=self._business_name(panel_dir, business_name),
            generated_at=_now_iso(),
            date_range_start=start_ts.date().isoformat(),
            date_range_end=end_date.date().isoformat(),
            dormant_capital=KpiDormantCapital(
                money=build_money(dormant_value),
                sku_count=int(metrics.loc[metrics["dormant"], "product_id"].nunique()),
                description="SKUs de baja rotación (sin venta suficiente o con más de 6 meses de stock)",
            ),
            stockout_risk=KpiStockoutRisk(
                critical_sku_count=int(critical["product_id"].nunique()),
                lost_sales_money=build_money(lost_value),
                description=(
                    "SKUs cuya cobertura no alcanza el lead time + "
                    f"{SAFETY_STOCK_DAYS:.0f} días de seguridad"
                ),
            ),
            recoverable_sales=KpiRecoverableSales(
                money=build_money(recoverable_value),
                sku_count=int(
                    metrics.loc[metrics["recoverable_value"] > 0, "product_id"].nunique()
                ),
                description="ventas no atendidas por quiebres observados en los últimos 30 días",
            ),
            alerts=self._alerts(critical, metrics),
            recommendations=self._recommendations(critical),
            findings=self._findings(critical, metrics, panel, end_date),
            methodology=MethodologySummary(
                history_months=max(1, round((end_date - start_ts).days / 30.44)),
                sku_count=int(metrics["product_id"].nunique()),
                branch_count=int(metrics["branch_id"].nunique()),
                mase=self._registry_mase(),
            ),
        )
        return report

    def summary(
        self, business_id: str | None = None, business_name: str | None = None
    ) -> DiagnosisSummaryResponse:
        """Dashboard payload: the full report plus a one-line headline."""
        report = self.report(business_id=business_id, business_name=business_name)
        headline = (
            f"{report.business_name}: {report.dormant_capital.money.formatted} de capital dormido "
            f"y {report.stockout_risk.critical_sku_count} SKUs en riesgo de quiebre."
        )
        return DiagnosisSummaryResponse(**report.model_dump(), headline=headline)

    # ------------------------------------------------------------- fragments
    def _alerts(self, critical: pd.DataFrame, metrics: pd.DataFrame) -> list[DiagnosisAlert]:
        alerts: list[DiagnosisAlert] = []
        urgent = critical.sort_values(
            ["days_of_cover", "lost_value"], ascending=[True, False]
        ).head(3)
        for _, row in urgent.iterrows():
            when = _cover_when(row["days_of_cover"])
            alerts.append(
                DiagnosisAlert(
                    severity="critical",
                    message=(
                        f"{row['product_name']} se agota {when} — "
                        f"pide {math.ceil(float(row['suggested_units']))} pzas hoy"
                    ),
                    product_id=str(row["product_id"]),
                    branch_id=str(row["branch_id"]),
                )
            )
        dormant = metrics[metrics["dormant"]].sort_values("dormant_value", ascending=False).head(2)
        for _, row in dormant.iterrows():
            reason = _dormant_reason(row)
            alerts.append(
                DiagnosisAlert(
                    severity="warning",
                    message=f"{row['product_name']}: {reason} — considera una promoción",
                    product_id=str(row["product_id"]),
                    branch_id=str(row["branch_id"]),
                )
            )
        return alerts[:TOP_ALERTS]

    def _recommendations(self, critical: pd.DataFrame) -> list[DiagnosisRecommendation]:
        table = critical[critical["suggested_units"] > 0].sort_values(
            ["days_of_cover", "lost_value"], ascending=[True, False]
        )
        recommendations: list[DiagnosisRecommendation] = []
        for _, row in table.head(TOP_RECOMMENDATIONS).iterrows():
            cover = row["days_of_cover"]
            recommendations.append(
                DiagnosisRecommendation(
                    product_id=str(row["product_id"]),
                    product_name=str(row["product_name"]),
                    branch_id=str(row["branch_id"]),
                    # Piezas se compran enteras: siempre hacia arriba.
                    suggested_units=math.ceil(float(row["suggested_units"])),
                    confidence_pct=int(row["confidence_pct"]),
                    days_of_cover=round(float(cover), 2) if not _missing(cover) else None,
                    unit_price_mxn=round(float(row["price"]), 2),
                )
            )
        return recommendations

    def _findings(
        self,
        critical: pd.DataFrame,
        metrics: pd.DataFrame,
        panel: pd.DataFrame,
        end_date: pd.Timestamp,
    ) -> list[DiagnosisFinding]:
        findings: list[DiagnosisFinding] = []

        if len(critical):
            top = critical.sort_values(
                ["days_of_cover", "lost_value"], ascending=[True, False]
            ).iloc[0]
            when = _cover_when(top["days_of_cover"])
            findings.append(
                DiagnosisFinding(
                    order=1,
                    title=f"{top['product_name']} en {top['branch_id']}",
                    detail=(
                        f"se agotará {when}. Nivel de servicio: 95%. "
                        f"Sugerido: pedir {math.ceil(float(top['suggested_units']))} pzas."
                    ),
                )
            )
        else:
            findings.append(
                DiagnosisFinding(
                    order=1,
                    title="Inventario sano",
                    detail=(
                        "Ningún SKU cae por debajo de su punto de riesgo "
                        f"(lead time + {SAFETY_STOCK_DAYS:.0f} días de seguridad)."
                    ),
                )
            )

        dormant = metrics[metrics["dormant"]].sort_values("dormant_value", ascending=False)
        if len(dormant):
            top = dormant.iloc[0]
            findings.append(
                DiagnosisFinding(
                    order=2,
                    title=f"{top['product_name']} sin rotación",
                    detail=(
                        f"{_dormant_reason(top)}. "
                        f"Valor inmovilizado: {format_money(float(top['dormant_value']))}."
                    ),
                )
            )
        else:
            findings.append(
                DiagnosisFinding(
                    order=2,
                    title="Sin capital dormido",
                    detail="Todos los SKUs registraron rotación en el último trimestre.",
                )
            )

        findings.append(self._pattern_finding(critical, panel, end_date))
        return findings

    def _pattern_finding(
        self, critical: pd.DataFrame, panel: pd.DataFrame, end_date: pd.Timestamp
    ) -> DiagnosisFinding:
        uplift = self._weekend_uplift(panel, end_date)
        if uplift is not None and uplift >= WEEKEND_UPLIFT_THRESHOLD:
            return DiagnosisFinding(
                order=3,
                title="Patrón estacional detectado",
                detail=(
                    f"las ventas suben {uplift:.0%} los fines de semana — "
                    "ajusta el stock los viernes."
                ),
            )
        trend = self._monthly_trend(panel, end_date)
        if trend is not None and abs(trend) >= TREND_THRESHOLD:
            direction = "al alza" if trend > 0 else "a la baja"
            return DiagnosisFinding(
                order=3,
                title="Tendencia mensual detectada",
                detail=(
                    f"la demanda va {direction} ({trend:+.0%} vs el mes anterior) — "
                    "revisa los puntos de pedido."
                ),
            )
        return DiagnosisFinding(
            order=3,
            title="Exposición a quiebres",
            detail=(
                f"{critical['product_id'].nunique()} SKUs operan por debajo de su punto de "
                f"riesgo (lead time + {SAFETY_STOCK_DAYS:.0f} días de seguridad) hoy."
            ),
        )


def _weekly_regularity(group: pd.DataFrame, end_date: pd.Timestamp) -> float:
    """Fraction of the last 8 weeks with at least one sale (0..1)."""
    window = group[group["date"] > end_date - pd.Timedelta(days=REGULARITY_WEEKS * 7)]
    if window.empty:
        return 0.0
    weeks = ((end_date - window["date"]).dt.days // 7).value_counts()
    return min(1.0, len(weeks) / REGULARITY_WEEKS)


def _missing(value: object) -> bool:
    """True for both ``None`` and the NaN a DataFrame makes of it."""
    return value is None or (isinstance(value, float) and math.isnan(value))


def _cover_when(cover: object) -> str:
    """Phrase for the time left before a stockout.

    Less than one day of cover reads ``hoy``; anything else rounds to whole
    days so the copy never says the nonsensical "se agotará en 0 días".
    """
    if _missing(cover) or float(cover) < 1.0:
        return "hoy"
    return f"en {float(cover):.0f} días"


def _dormant_reason(row: pd.Series) -> str:
    """Human-readable reason why a series counts as dormant capital.

    Dead stock (no recent sales) and slow-moving stock (months of cover) get
    different wording so the finding explains the *why*, not just the value.
    """
    days = row.get("days_since_sale")
    if _missing(days):
        return "todo el trimestre sin ventas"
    weeks = round(float(days) / 7)
    if weeks >= 3:
        return f"{weeks} semanas sin venta"
    cover = row.get("days_of_cover")
    months = max(6, round(float(cover) / 30)) if not _missing(cover) else 6
    return f"rotación muy lenta: {months} meses de stock al ritmo actual"
