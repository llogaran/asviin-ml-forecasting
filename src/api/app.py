"""API HTTP de CABAL — Reabasto Inteligente (SPEC 4.7).

La aplicación es un adaptador HTTP delgado sobre
:class:`src.api.service.ForecastService`: concentra autenticación, CORS,
validación de solicitudes, mapeo de errores y métricas, y nunca carga los
artefactos del modelo por sí misma. ``create_app`` acepta un servicio opcional
para que las pruebas (y el agente, si hace falta) inyecten un modelo de prueba.

Mapa de endpoints
-----------------
``GET  /health``         liveness, siempre abierto e independiente del modelo
``GET  /ready``          readiness, fuerza la carga perezosa (503 si no hay modelo)
``GET  /model``          metadatos del modelo campeón en el registro
``GET  /products?q=``    catálogo de productos con filtro de texto libre opcional
``POST /forecast``       pronóstico recursivo p10/p50/p90
``POST /recommendation`` recomendación de punto y cantidad de reabasto
``GET  /metrics``        contadores JSON (solicitudes, errores, tiempo activo)

Notas de diseño
---------------
* El ``app`` a nivel de módulo solo existe para ``uvicorn src.api.app:app``. Se
  construye con :func:`src.config.get_settings` al importar, pero no toca el
  modelo hasta la primera solicitud (el servicio es perezoso).
* Cuando ``settings.api_key`` está definido, toda ruta salvo ``/health``
  (incluidas ``/docs`` y ``/openapi.json``) exige ``X-API-Key``. CORS se
  registra después del middleware de autenticación/métricas, así que las
  solicitudes de preflight las responde la capa CORS y las respuestas 401
  conservan sus cabeceras CORS.
* Las métricas son contadores locales al proceso, creados por instancia de la
  aplicación (sin dependencia de monitoreo externo) y se reinician al reiniciar;
  una solicitud a ``/metrics`` se contabiliza después de tomar su propia
  instantánea.
"""

from __future__ import annotations

import logging
import secrets
import threading
import time
from collections.abc import Callable
from typing import Annotated, Any, TypeVar

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src import __version__
from src.config import get_settings

from .models import (
    ErrorResponse,
    ForecastRequest,
    ForecastResponse,
    HealthResponse,
    MetricsResponse,
    ModelInfoResponse,
    ProductListResponse,
    ProductSummary,
    ReadyResponse,
    RecommendationRequest,
    RecommendationResponse,
)
from .service import ForecastService, ModelUnavailableError
from .v1 import build_v1_router

LOGGER = logging.getLogger(__name__)

HEALTH_PATH = "/health"
AUTH_ERROR_DETAIL = "Missing or invalid API key: send the X-API-Key header."
T = TypeVar("T")

#: OpenAPI documentation for the cross-cutting error responses.
STANDARD_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "Missing or invalid API key."},
    404: {"model": ErrorResponse, "description": "Unknown product or branch."},
    503: {"model": ErrorResponse, "description": "Model artifacts are not available."},
}


def _normalize_path(path: str) -> str:
    """Normalize a request path so ``/health/`` is treated like ``/health``."""
    return path.rstrip("/") or "/"


def _api_key_valid(provided: str | None, expected: str) -> bool:
    """Constant-time comparison of the header value against the configured key."""
    if not provided:
        return False
    return secrets.compare_digest(provided.encode("utf-8"), expected.encode("utf-8"))


def _error_detail(exc: KeyError) -> str:
    """Avoid the extra quotes ``str(KeyError(...))`` adds around the message."""
    return str(exc.args[0]) if exc.args else str(exc)


def _translate(func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    """Map service/forecaster exceptions to the HTTP status codes of SPEC 4.7."""
    try:
        return func(*args, **kwargs)
    except ModelUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=_error_detail(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class _Metrics:
    """Thread-safe in-process request counters (one instance per app)."""

    def __init__(self) -> None:
        self._started_at = time.monotonic()
        self._lock = threading.Lock()
        self.requests_total = 0
        self.forecast_requests = 0
        self.recommendation_requests = 0
        self.errors_total = 0

    def record(self, path: str, status_code: int) -> None:
        """Count one completed request and, when applicable, the endpoint bucket."""
        with self._lock:
            self.requests_total += 1
            if path == "/forecast":
                self.forecast_requests += 1
            elif path == "/recommendation":
                self.recommendation_requests += 1
            if status_code >= 400:
                self.errors_total += 1

    def snapshot(self) -> dict[str, int | float]:
        """Return a consistent copy of the counters plus the app uptime."""
        with self._lock:
            return {
                "requests_total": self.requests_total,
                "forecast_requests": self.forecast_requests,
                "recommendation_requests": self.recommendation_requests,
                "errors_total": self.errors_total,
                "uptime_seconds": round(time.monotonic() - self._started_at, 3),
            }


def create_app(
    service: ForecastService | None = None,
    diagnosis_service: Any | None = None,
) -> FastAPI:
    """Construye una aplicación FastAPI configurada (SPEC 4.7 + M9/M9.1).

    Args:
        service: Servicio opcional a inyectar; por defecto se crea uno perezoso a
            partir de ``MLFC_DATA_DIR``/``MLFC_ARTIFACTS_DIR``.
        diagnosis_service: :class:`~src.diagnosis.service.DiagnosisService` opcional
            para los endpoints ``/api/v1/diagnosis/*``; por defecto se construye uno
            con la misma configuración (tipado ``Any`` para evitar un import circular).
    """
    settings = get_settings()
    forecast_service = service if service is not None else ForecastService()
    metrics = _Metrics()

    app = FastAPI(
        title="CABAL — Reabasto Inteligente",
        version=__version__,
        summary="El inventario exacto. Tu dinero en su lugar. Pronóstico de demanda y recomendaciones de reabasto en MXN.",
        description=__doc__,
    )

    async def auth_and_metrics(request: Request, call_next: Callable[[Request], Any]) -> Any:
        """Aplica la API key opcional y contabiliza la solicitud completada."""
        path = _normalize_path(request.url.path)
        if (
            settings.api_key is not None
            and path != HEALTH_PATH
            and request.method != "OPTIONS"
            and not _api_key_valid(request.headers.get("X-API-Key"), settings.api_key)
        ):
            metrics.record(path, 401)
            return JSONResponse(
                status_code=401,
                content={"detail": AUTH_ERROR_DETAIL},
                headers={"WWW-Authenticate": "X-API-Key"},
            )
        try:
            response = await call_next(request)
        except Exception:
            metrics.record(path, 500)
            raise
        metrics.record(path, response.status_code)
        return response

    # Middleware added later wraps the earlier ones: CORS stays outermost so that
    # preflight requests never require an API key and every response (including
    # 401s from the auth guard) gets the CORS headers. It is only registered when
    # an explicit allow-list is configured (empty default = same-origin only).
    app.middleware("http")(auth_and_metrics)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    app.include_router(build_v1_router(forecast_service, diagnosis_service))

    @app.get("/health", response_model=HealthResponse, tags=["ops"])
    def health() -> HealthResponse:
        """Sonda de liveness: siempre abierta e independiente de los artefactos del modelo."""
        return HealthResponse(status="ok")

    @app.get(
        "/ready", response_model=ReadyResponse, responses=STANDARD_ERROR_RESPONSES, tags=["ops"]
    )
    def ready() -> ReadyResponse:
        """Sonda de readiness: carga el modelo de forma perezosa y devuelve 503 si falta."""
        info = _translate(forecast_service.model_info)
        return ReadyResponse(
            status="ready",
            model=str(info["model"]),
            model_version=str(info["model_version"]),
        )

    @app.get(
        "/model",
        response_model=ModelInfoResponse,
        responses=STANDARD_ERROR_RESPONSES,
        tags=["model"],
    )
    def model_info() -> ModelInfoResponse:
        """Devuelve los metadatos y métricas del modelo campeón en el registro."""
        info = _translate(forecast_service.model_info)
        return ModelInfoResponse.model_validate(info)

    @app.get(
        "/products",
        response_model=ProductListResponse,
        responses=STANDARD_ERROR_RESPONSES,
        tags=["catalog"],
    )
    def products(
        q: Annotated[
            str | None,
            Query(
                max_length=100,
                description="Filtro sin distinguir mayúsculas/acentos sobre id, nombre o categoría.",
            ),
        ] = None,
    ) -> ProductListResponse:
        """Lista los productos del dataset de entrenamiento, opcionalmente filtrados por ``q``."""
        rows = _translate(forecast_service.list_products, q)
        return ProductListResponse(
            query=q,
            count=len(rows),
            products=[ProductSummary.model_validate(row) for row in rows],
        )

    @app.post(
        "/forecast",
        response_model=ForecastResponse,
        responses=STANDARD_ERROR_RESPONSES,
        tags=["inference"],
    )
    def forecast(payload: ForecastRequest) -> ForecastResponse:
        """Pronostica unidades por día p10/p50/p90 para un producto en una sucursal."""
        result = _translate(
            forecast_service.forecast,
            payload.product_id,
            payload.branch_id,
            horizon_days=payload.horizon_days,
        )
        return ForecastResponse.model_validate(result)

    @app.post(
        "/recommendation",
        response_model=RecommendationResponse,
        responses=STANDARD_ERROR_RESPONSES,
        tags=["inference"],
    )
    def recommendation(payload: RecommendationRequest) -> RecommendationResponse:
        """Recomienda una cantidad de reabasto a partir del pronóstico y el stock actual."""
        result = _translate(
            forecast_service.recommend,
            payload.product_id,
            payload.branch_id,
            horizon_days=payload.horizon_days,
            service_level=payload.service_level,
        )
        return RecommendationResponse.model_validate(result)

    @app.get("/metrics", response_model=MetricsResponse, tags=["ops"])
    def metrics_endpoint() -> MetricsResponse:
        """Devuelve los contadores de solicitudes del proceso (se reinician al reiniciar)."""
        return MetricsResponse.model_validate(metrics.snapshot())

    return app


#: ASGI entry point for ``uvicorn src.api.app:app`` (lazy: no artifacts at import).
app = create_app()
