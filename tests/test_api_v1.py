"""Integration tests for the /api/v1 endpoints (M9/M9.1).

A tiny dataset is generated, ETLed and quick-trained once per module (same
pattern as ``test_api.py``) so the chat agent has a real forecaster. The
diagnosis and ingest endpoints are pointed at temporary data directories via
``MLFC_DATA_DIR`` so tenant panels never touch the repository.
"""

from __future__ import annotations

import io
import shutil
from pathlib import Path
from types import SimpleNamespace

import pypdf
import pytest
from fastapi.testclient import TestClient
from src.api.app import create_app
from src.api.service import ForecastService
from src.config import Settings
from src.pipelines.etl import run_etl
from src.pipelines.synthetic_generator import generate_dataset
from src.pipelines.train import train

N_DAYS = 120
N_PRODUCTS = 4
N_BRANCHES = 2

CSV_TEXT = """Fecha,Sucursal,SKU,Producto,Cantidad,Precio,Existencia,Costo,Categoria,Entrega
01/09/2026,CENTRO,SKU-1,Martillo,2,10.0,10,4.0,Herramientas,5
01/09/2026,CENTRO,SKU-1,Martillo,3,10.0,10,4.0,Herramientas,5
02/09/2026,CENTRO,SKU-2,Llave,1,5.5,100,4.0,Herramientas,5
03/09/2026,NORTE,SKU-1,Martillo,2,10.0,4,4.0,Herramientas,5
04/09/2026,NORTE,SKU-9,Clavo roto,no-numero,5,0,1,2,3
05/09/2026,NORTE,SKU-2,Llave,1,5.5,2,4.0,Herramientas,5
"""

MAPPING = {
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


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """No ambient auth/LLM/ingest/CORS settings; every app starts from the defaults."""
    for name in (
        "MLFC_API_KEY",
        "MLFC_CORS_ORIGINS",
        "MLFC_ENV",
        "MLFC_ALLOW_INGEST",
        "OPENAI_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="module")
def trained(tmp_path_factory: pytest.TempPathFactory) -> SimpleNamespace:
    root = tmp_path_factory.mktemp("api_v1")
    data_dir = root / "data"
    paths = generate_dataset(
        data_dir, days=N_DAYS, n_products=N_PRODUCTS, n_branches=N_BRANCHES, seed=61
    )
    run_etl(paths["raw_dir"], data_dir / "processed" / "demand_daily.csv")
    artifacts_dir = root / "artifacts"
    train(data_dir, artifacts_dir, quick=True)
    return SimpleNamespace(data_dir=data_dir, artifacts_dir=artifacts_dir)


@pytest.fixture()
def client(trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TestClient:
    """App backed by the trained model and a writable data directory."""
    monkeypatch.setenv("MLFC_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MLFC_ARTIFACTS_DIR", str(trained.artifacts_dir))
    # The committed default panel is copied in so diagnosis works out of the box.
    (tmp_path / "data" / "processed").mkdir(parents=True)
    shutil.copy(
        trained.data_dir / "processed" / "demand_daily.csv",
        tmp_path / "data" / "processed" / "demand_daily.csv",
    )
    return TestClient(create_app(ForecastService(trained.data_dir, trained.artifacts_dir)))


def _ingest_payload(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "business_id": "tienda-1",
        "business_name": "Tlapalería Prueba",
        "csv": CSV_TEXT,
        "mapping": MAPPING,
    }
    payload.update(overrides)
    return payload


# --------------------------------------------------------------------- ingest
def test_ingest_creates_tenant_and_diagnoses_it(client: TestClient) -> None:
    response = client.post("/api/v1/ingest", json=_ingest_payload())
    assert response.status_code == 201
    body = response.json()
    assert body["business_id"] == "tienda-1"
    assert body["business_name"] == "Tlapalería Prueba"
    assert body["rows_ingested"] == 5  # the broken row is skipped, not fatal
    assert body["rows_skipped"] == 1
    assert body["errors"][0]["line"] == 6
    assert body["product_count"] == 2
    assert body["branch_count"] == 2
    assert body["date_start"] == "2026-09-01"
    assert body["date_end"] == "2026-09-05"

    # The tenant is immediately diagnosable, with its commercial name.
    summary = client.get("/api/v1/diagnosis/summary", params={"business_id": "tienda-1"})
    assert summary.status_code == 200
    report = summary.json()
    assert report["business_id"] == "tienda-1"
    assert report["business_name"] == "Tlapalería Prueba"
    assert "dormant_capital" in report
    assert "stockout_risk" in report
    assert "recoverable_sales" in report
    assert report["headline"].startswith("Tlapalería Prueba")


def test_ingest_requires_api_key_when_configured(
    trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MLFC_API_KEY", "test-secret")
    monkeypatch.setenv("MLFC_DATA_DIR", str(tmp_path / "data"))
    locked = TestClient(create_app(ForecastService(trained.data_dir, trained.artifacts_dir)))
    assert locked.post("/api/v1/ingest", json=_ingest_payload()).status_code == 401
    assert locked.get("/api/v1/diagnosis/summary").status_code == 401


def test_ingest_invalid_mapping_returns_422(client: TestClient) -> None:
    bad_column = _ingest_payload()
    bad_column["mapping"] = {**MAPPING, "units_sold": "NoExiste"}
    assert client.post("/api/v1/ingest", json=bad_column).status_code == 422

    missing_required = _ingest_payload()
    missing_required["mapping"] = {
        key: value for key, value in MAPPING.items() if key != "units_sold"
    }
    response = client.post("/api/v1/ingest", json=missing_required)
    assert response.status_code == 422
    # Pydantic reports the missing field inside the structured error list.
    assert "units_sold" in str(response.json()["detail"])


def test_ingest_rejects_bad_business_id(client: TestClient) -> None:
    traversal = _ingest_payload(business_id="../etc")
    assert client.post("/api/v1/ingest", json=traversal).status_code == 422


def test_ingest_all_rows_invalid_returns_422(client: TestClient) -> None:
    garbage = _ingest_payload(csv="Fecha,Sucursal,SKU,Cantidad\nno,es,una,fecha")
    response = client.post("/api/v1/ingest", json=garbage)
    assert response.status_code == 422
    assert "Ninguna fila" in response.json()["detail"]


def test_ingest_disabled_in_production_returns_403(
    trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MLFC_ENV", "production")
    monkeypatch.delenv("MLFC_ALLOW_INGEST", raising=False)
    monkeypatch.setenv("MLFC_DATA_DIR", str(tmp_path / "data"))
    app = create_app(ForecastService(trained.data_dir, trained.artifacts_dir))
    response = TestClient(app).post("/api/v1/ingest", json=_ingest_payload())
    assert response.status_code == 403
    assert "deshabilitada" in response.json()["detail"]
    assert not (tmp_path / "data" / "tenants").exists()


def test_allow_ingest_env_overrides_production(
    trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MLFC_ENV", "production")
    monkeypatch.setenv("MLFC_ALLOW_INGEST", "true")
    monkeypatch.setenv("MLFC_DATA_DIR", str(tmp_path / "data"))
    app = create_app(ForecastService(trained.data_dir, trained.artifacts_dir))
    response = TestClient(app).post("/api/v1/ingest", json=_ingest_payload())
    assert response.status_code == 201


def test_settings_allow_ingest_and_cors_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MLFC_ENV", raising=False)
    monkeypatch.delenv("MLFC_ALLOW_INGEST", raising=False)
    assert Settings().allow_ingest is True
    assert Settings().cors_origins == ()

    monkeypatch.setenv("MLFC_ENV", "production")
    assert Settings().allow_ingest is False

    monkeypatch.setenv("MLFC_ALLOW_INGEST", "true")
    assert Settings().allow_ingest is True

    monkeypatch.setenv("MLFC_ENV", "dev")
    monkeypatch.setenv("MLFC_ALLOW_INGEST", "false")
    assert Settings().allow_ingest is False


# ------------------------------------------- production tenant-read guard
def _production_client(trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """App created with ``MLFC_ENV=production`` and no API key configured."""
    monkeypatch.setenv("MLFC_ENV", "production")
    monkeypatch.delenv("MLFC_API_KEY", raising=False)
    return TestClient(create_app(ForecastService(trained.data_dir, trained.artifacts_dir)))


def test_production_tenant_read_without_api_key_returns_403(
    client: TestClient, trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert client.post("/api/v1/ingest", json=_ingest_payload()).status_code == 201
    production = _production_client(trained, monkeypatch)
    params = {"business_id": "tienda-1"}

    summary = production.get("/api/v1/diagnosis/summary", params=params)
    assert summary.status_code == 403
    assert "MLFC_API_KEY" in summary.json()["detail"]

    recommendations = production.get("/api/v1/diagnosis/recommendations", params=params)
    assert recommendations.status_code == 403

    pdf = production.post("/api/v1/diagnosis/pdf", json={"businessId": "tienda-1"})
    assert pdf.status_code == 403


def test_production_demo_read_without_api_key_returns_200(
    client: TestClient, trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch
) -> None:
    production = _production_client(trained, monkeypatch)
    assert production.get("/api/v1/diagnosis/summary").status_code == 200
    assert (
        production.get("/api/v1/diagnosis/summary", params={"business_id": "demo"}).status_code
        == 200
    )
    assert (
        production.get(
            "/api/v1/diagnosis/recommendations", params={"business_id": "BIZ-001"}
        ).status_code
        == 200
    )
    pdf = production.post("/api/v1/diagnosis/pdf", json={"businessId": "demo"})
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"


def test_dev_tenant_read_without_api_key_returns_200(client: TestClient) -> None:
    assert client.post("/api/v1/ingest", json=_ingest_payload()).status_code == 201
    params = {"business_id": "tienda-1"}
    assert client.get("/api/v1/diagnosis/summary", params=params).status_code == 200
    assert client.get("/api/v1/diagnosis/recommendations", params=params).status_code == 200
    assert client.post("/api/v1/diagnosis/pdf", json={"businessId": "tienda-1"}).status_code == 200


# ------------------------------------------------------------------ diagnosis
def test_diagnosis_summary_default_business(client: TestClient) -> None:
    response = client.get("/api/v1/diagnosis/summary")
    assert response.status_code == 200
    body = response.json()
    assert body["business_id"] == "BIZ-001"
    assert set(body) >= {
        "business_id",
        "business_name",
        "headline",
        "dormant_capital",
        "stockout_risk",
        "recoverable_sales",
        "alerts",
        "recommendations",
        "findings",
        "methodology",
    }
    assert body["dormant_capital"]["money"]["formatted"].endswith("MXN")
    assert len(body["findings"]) == 3


def test_diagnosis_rejects_traversal_business_id(client: TestClient) -> None:
    summary = client.get("/api/v1/diagnosis/summary", params={"business_id": "../evil"})
    assert summary.status_code == 422

    encoded = client.get(
        "/api/v1/diagnosis/recommendations", params={"business_id": "..%2F..%2Fetc"}
    )
    assert encoded.status_code == 422

    pdf = client.post("/api/v1/diagnosis/pdf", json={"businessId": "../evil"})
    assert pdf.status_code == 422


def test_unknown_tenant_returns_404(client: TestClient) -> None:
    summary = client.get("/api/v1/diagnosis/summary", params={"business_id": "no-such-tenant"})
    assert summary.status_code == 404
    assert "no-such-tenant" in summary.json()["detail"]

    recommendations = client.get(
        "/api/v1/diagnosis/recommendations", params={"business_id": "no-such-tenant"}
    )
    assert recommendations.status_code == 404

    pdf = client.post("/api/v1/diagnosis/pdf", json={"businessId": "no-such-tenant"})
    assert pdf.status_code == 404


def test_diagnosis_pdf_rejects_removed_logo_url(client: TestClient) -> None:
    response = client.post(
        "/api/v1/diagnosis/pdf",
        json={"businessId": "demo", "logoUrl": "http://127.0.0.1:8026/logo.png"},
    )
    assert response.status_code == 422


def test_invalid_date_range_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/v1/diagnosis/pdf",
        json={
            "businessId": "demo",
            "dateRange": {"start": "2026-13-01", "end": "2026-13-31"},
        },
    )
    assert response.status_code == 422
    assert "no es una fecha válida" in response.json()["detail"]


def test_cors_only_registered_with_configured_origins(
    trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MLFC_DATA_DIR", str(tmp_path / "data"))
    origin = "https://app.example"
    monkeypatch.setenv("MLFC_CORS_ORIGINS", origin)
    app = create_app(ForecastService(trained.data_dir, trained.artifacts_dir))
    response = TestClient(app).get("/health", headers={"Origin": origin})
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == origin


def test_cors_not_registered_by_default(client: TestClient) -> None:
    response = client.get("/health", headers={"Origin": "https://app.example"})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_diagnosis_recommendations_envelope(client: TestClient) -> None:
    response = client.get("/api/v1/diagnosis/recommendations")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == len(body["recommendations"]) <= 5
    for row in body["recommendations"]:
        assert set(row) == {
            "product_id",
            "product_name",
            "branch_id",
            "suggested_units",
            "confidence_pct",
            "days_of_cover",
            "unit_price_mxn",
        }
        assert 0 < row["suggested_units"]
        assert 50 <= row["confidence_pct"] <= 95


def test_diagnosis_pdf_contract(client: TestClient) -> None:
    # The tenant must be ingested first: unknown tenants are a 404, not a fallback.
    assert client.post("/api/v1/ingest", json=_ingest_payload()).status_code == 201
    response = client.post(
        "/api/v1/diagnosis/pdf",
        json={"businessId": "tienda-1", "businessName": "Tlapalería Prueba"},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert "diagnostico-tlapaleria-prueba.pdf" in response.headers["content-disposition"]

    pdf_bytes = response.content
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) < 500 * 1024
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) == 1
    text = reader.pages[0].extract_text()
    assert "Tlapalería Prueba" in text
    assert "CAPITAL DORMIDO" in text
    assert "RIESGO DE QUIEBRE" in text
    assert "VENTAS RECUPERABLES" in text


def test_diagnosis_pdf_with_date_range(client: TestClient) -> None:
    response = client.post(
        "/api/v1/diagnosis/pdf",
        json={"businessId": "demo", "dateRange": {"start": "2026-01-01", "end": "2027-01-01"}},
    )
    assert response.status_code == 422  # the demo panel ends in 2025

    empty = client.post(
        "/api/v1/diagnosis/pdf",
        json={"businessId": "demo", "dateRange": {"start": "2030-01-01", "end": "2030-12-31"}},
    )
    assert empty.status_code == 422


def test_diagnosis_without_data_returns_503(
    trained: SimpleNamespace, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MLFC_DATA_DIR", str(tmp_path / "empty"))
    app = create_app(ForecastService(trained.data_dir, trained.artifacts_dir))
    empty_client = TestClient(app)
    response = empty_client.get("/api/v1/diagnosis/summary")
    assert response.status_code == 503
    assert "No se pudo leer" in response.json()["detail"] or "panel" in response.json()["detail"]


# --------------------------------------------------------------- agent chat
def test_agent_chat_answers_in_spanish(client: TestClient) -> None:
    products = client.get("/products").json()["products"]
    name = products[0]["name"]
    response = client.post(
        "/api/v1/agent/chat", json={"question": f"¿Cuánto debo pedir de {name}?"}
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"answer", "mode", "tool_calls", "data"}
    assert body["mode"] == "offline"
    assert "unidades" in body["answer"]
    assert body["data"] is not None
    assert body["data"]["reorder_quantity"] >= 0


def test_agent_chat_requires_content(client: TestClient) -> None:
    assert client.post("/api/v1/agent/chat", json={"question": ""}).status_code == 422
    assert client.post("/api/v1/agent/chat", json={}).status_code == 422


def test_agent_chat_without_model_returns_503(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("MLFC_DATA_DIR", str(tmp_path / "data"))
    app = create_app(ForecastService(tmp_path / "data", tmp_path / "artifacts"))
    response = TestClient(app).post(
        "/api/v1/agent/chat", json={"question": "¿Cuánto debo pedir del Martillo?"}
    )
    assert response.status_code == 503
    assert "not available" in response.json()["detail"]
