"""``/api/v1`` router: CSV onboarding, diagnosis, PDF and the chat agent (M9/M9.1).

The versioned router complements the original root endpoints (which stay
unprefixed for backward compatibility with M5 clients). It owns three
collaborators, all injectable through :func:`src.api.app.create_app`:

* :func:`src.pipelines.ingest.ingest_csv` — converts a mapped client CSV into
  a tenant panel on disk;
* :class:`~src.diagnosis.service.DiagnosisService` — computes the executive
  KPIs from the tenant panel (or the default dataset);
* :func:`src.agent.answer` — the M7 Spanish assistant, executed against the
  same forecaster that backs ``POST /forecast``.

Error mapping follows the app conventions: ``IngestError``, an invalid
``businessId`` and bad date ranges -> 422, an unknown tenant -> 404, a disabled
``POST /ingest`` or an anonymous production tenant read -> 403, missing data ->
503, model problems -> 503 via ``ModelUnavailableError``.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Response

from src.agent import answer as agent_answer
from src.config import Settings, get_settings
from src.data_contracts.validation import BUSINESS_ID_PATTERN
from src.diagnosis.models import DiagnosisReport, DiagnosisSummaryResponse
from src.diagnosis.service import (
    DEFAULT_BUSINESS_ALIASES,
    DiagnosisDataError,
    DiagnosisService,
    InvalidBusinessId,
    InvalidDateRange,
    TenantNotFound,
)
from src.pipelines.ingest import IngestError, ingest_csv
from src.reports.pdf import build_pdf

from .models import (
    AgentChatRequest,
    AgentChatResponse,
    DiagnosisPdfRequest,
    DiagnosisRecommendationsResponse,
    ErrorResponse,
    IngestRequest,
    IngestResponse,
    IngestRowError,
)
from .service import ForecastService, ModelUnavailableError

LOGGER = logging.getLogger(__name__)

PDF_MEDIA_TYPE = "application/pdf"

INGEST_DISABLED_DETAIL = (
    "La ingesta de datos está deshabilitada en este entorno. "
    "Un administrador debe habilitarla con MLFC_ALLOW_INGEST=true."
)

TENANT_READ_FORBIDDEN_DETAIL = (
    "La lectura de datos de un tenant está deshabilitada en producción sin credenciales. "
    "Configura MLFC_API_KEY y envía el header X-API-Key para consultar sus diagnósticos."
)

STANDARD_ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    403: {
        "model": ErrorResponse,
        "description": "Ingest is disabled or a production tenant read has no API key.",
    },
    404: {"model": ErrorResponse, "description": "Tenant not found."},
    422: {
        "model": ErrorResponse,
        "description": "Invalid business id, mapping, dates or question.",
    },
    503: {"model": ErrorResponse, "description": "No dataset available for the business."},
}


def _slugify(value: str) -> str:
    """Accent-free, dash-separated slug for download file names."""
    decomposed = unicodedata.normalize("NFKD", value)
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]+", "-", plain.casefold()).strip("-") or "demo"


def _diagnosis_http_error(exc: Exception, *, has_date_range: bool) -> HTTPException:
    """Map diagnosis-domain exceptions to the documented HTTP status codes."""
    if isinstance(exc, (InvalidBusinessId, InvalidDateRange)):
        return HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, TenantNotFound):
        return HTTPException(status_code=404, detail=str(exc))
    # DiagnosisDataError: an unusable range is a client error, a missing panel is not.
    return HTTPException(status_code=422 if has_date_range else 503, detail=str(exc))


def _is_production(settings: Settings) -> bool:
    """Whether ``MLFC_ENV`` selects production (case/whitespace tolerant)."""
    return settings.env.strip().casefold() == "production"


def _require_tenant_read_access(business_id: str | None, settings: Settings) -> None:
    """Block anonymous production reads of a real tenant panel.

    Demo/default reads (no id, ``demo`` or ``BIZ-001``) stay open so the
    commercial demo keeps working without credentials. When an API key is
    configured the auth middleware already rejects anonymous callers, so this
    guard only covers the keyless production deployment.
    """
    if (
        _is_production(settings)
        and settings.api_key is None
        and business_id
        and business_id not in DEFAULT_BUSINESS_ALIASES
    ):
        raise HTTPException(status_code=403, detail=TENANT_READ_FORBIDDEN_DETAIL)


def build_v1_router(
    forecast_service: ForecastService,
    diagnosis_service: DiagnosisService | None = None,
    settings: Settings | None = None,
) -> APIRouter:
    """Assemble the ``/api/v1`` router with its collaborators bound."""
    resolved = settings or get_settings()
    diagnosis = diagnosis_service or DiagnosisService(resolved.data_dir, resolved.artifacts_dir)
    data_dir = Path(resolved.data_dir)
    router = APIRouter(prefix="/api/v1", tags=["v1"])

    def _report(
        business_id: str | None, business_name: str | None, **range_kwargs: str | None
    ) -> DiagnosisReport:
        try:
            return diagnosis.report(
                business_id=business_id, business_name=business_name, **range_kwargs
            )
        except (DiagnosisDataError, InvalidBusinessId, InvalidDateRange, TenantNotFound) as exc:
            raise _diagnosis_http_error(exc, has_date_range=bool(range_kwargs)) from exc

    @router.post(
        "/ingest",
        response_model=IngestResponse,
        status_code=201,
        responses=STANDARD_ERROR_RESPONSES,
    )
    def ingest(payload: IngestRequest) -> IngestResponse:
        """Validate a mapped CSV and store it as the tenant's canonical panel."""
        if not resolved.allow_ingest:
            raise HTTPException(status_code=403, detail=INGEST_DISABLED_DETAIL)
        try:
            result = ingest_csv(
                csv_text=payload.csv,
                mapping=payload.mapping.model_dump(),
                business_id=payload.business_id,
                business_name=payload.business_name,
                data_dir=data_dir,
            )
        except IngestError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return IngestResponse(
            **{
                **result.__dict__,
                "errors": [IngestRowError(line=e.line, error=e.error) for e in result.errors],
            }
        )

    @router.get(
        "/diagnosis/summary",
        response_model=DiagnosisSummaryResponse,
        responses=STANDARD_ERROR_RESPONSES,
    )
    def diagnosis_summary(
        business_id: Annotated[
            str | None,
            Query(
                pattern=BUSINESS_ID_PATTERN.pattern,
                description="Tenant id; `demo`/`BIZ-001` or absent use the demo dataset.",
            ),
        ] = None,
        business_name: Annotated[str | None, Query(max_length=120)] = None,
    ) -> DiagnosisSummaryResponse:
        """Executive dashboard payload: the three KPIs, alerts and tables."""
        _require_tenant_read_access(business_id, resolved)
        try:
            return diagnosis.summary(business_id=business_id, business_name=business_name)
        except (DiagnosisDataError, InvalidBusinessId, InvalidDateRange, TenantNotFound) as exc:
            raise _diagnosis_http_error(exc, has_date_range=False) from exc

    @router.get(
        "/diagnosis/recommendations",
        response_model=DiagnosisRecommendationsResponse,
        responses=STANDARD_ERROR_RESPONSES,
    )
    def diagnosis_recommendations(
        business_id: Annotated[
            str | None,
            Query(
                pattern=BUSINESS_ID_PATTERN.pattern,
                description="Tenant id; `demo`/`BIZ-001` or absent use the demo dataset.",
            ),
        ] = None,
    ) -> DiagnosisRecommendationsResponse:
        """Top products to replenish this week (units, confidence, cover)."""
        _require_tenant_read_access(business_id, resolved)
        report = _report(business_id, None)
        return DiagnosisRecommendationsResponse(
            business_id=report.business_id,
            count=len(report.recommendations),
            recommendations=report.recommendations,
        )

    @router.post(
        "/diagnosis/pdf",
        responses={
            200: {
                "content": {PDF_MEDIA_TYPE: {}},
                "description": "One-page A4 PDF (< 500 KB).",
            },
            **STANDARD_ERROR_RESPONSES,  # type: ignore[arg-type]
        },
    )
    def diagnosis_pdf(payload: DiagnosisPdfRequest) -> Response:
        """Generate the one-page executive diagnosis PDF (server-side)."""
        _require_tenant_read_access(payload.business_id, resolved)
        date_range = payload.date_range or {}
        report = _report(
            payload.business_id,
            payload.business_name,
            date_start=date_range.get("start"),
            date_end=date_range.get("end"),
        )
        pdf_bytes = build_pdf(report, demo_url=resolved.demo_url)
        filename = f"diagnostico-{_slugify(report.business_name)}.pdf"
        return Response(
            content=pdf_bytes,
            media_type=PDF_MEDIA_TYPE,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )

    @router.post(
        "/agent/chat",
        response_model=AgentChatResponse,
        responses=STANDARD_ERROR_RESPONSES,
    )
    def agent_chat(payload: AgentChatRequest) -> AgentChatResponse:
        """Ask the Spanish inventory assistant a question (M7 over HTTP)."""
        try:
            result = agent_answer(payload.question, forecast_service.forecaster())
        except ModelUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except (KeyError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return AgentChatResponse.model_validate(result)

    return router
