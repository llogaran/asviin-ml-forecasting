# CABAL — Reabasto Inteligente

![CABAL — por Soberana IA](docs/assets/cabal-logo.svg)

> **El inventario exacto. Tu dinero en su lugar.**
>
> **por Soberana IA**

CABAL convierte tus ventas en decisiones de reabasto: qué pedir, qué está por agotarse y
cuánto capital tienes dormido, en pesos y sin hoja de cálculo. Es un producto de
**Soberana IA**; la identidad, la voz y la arquitectura de marca viven en
[docs/BRAND.md](docs/BRAND.md).

CABAL nació del ERP real **Asviin**; hoy funciona con cualquier CSV o Excel de ventas.
Asviin es solo el origen del contrato de datos: no es una dependencia ni una marca que el
cliente final necesite conocer.

**Demo pública:** [cabal.soberanaia.com](https://cabal.soberanaia.com)
(plan Free: la primera visita tras 15 min inactivos puede tardar ~60 s). El hostname
`soberana-reabasto-demo.onrender.com` queda como respaldo interno del servicio Render.

[![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/release/python-3123/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![CI](https://github.com/llogaran/asviin-ml-forecasting/actions/workflows/ci.yml/badge.svg)](https://github.com/llogaran/asviin-ml-forecasting/actions/workflows/ci.yml)

---

## El problema, en una frase

Una PyME compra con la intuición o con el promedio del mes pasado. Si compra de menos,
pierde ventas y paga sobreprecio por compras urgentes; si compra de más, inmoviliza
capital y llena el almacén de producto que no rota. CABAL convierte el histórico de
ventas y existencias en una recomendación concreta: **cuánto pedir, de qué SKU y en qué
sucursal**, con las cifras en **MXN**.

## Cómo funciona (el embudo completo)

1. **Sube tu CSV o Excel.** La primera hoja del Excel y los encabezados de la fila 1; no
   hace falta un formato especial ni instalar nada.
2. **Mapea tus columnas.** El asistente de onboarding detecta y propone el mapeo a los
   campos canónicos (fecha, SKU, sucursal, unidades, stock, precio, costo, categoría,
   lead time y nombre). Tú confirmas.
3. **Recibe el diagnóstico.** Tres KPIs ejecutivos en MXN, alertas del día y el top de
   productos a reponer esta semana.
4. **Descarga el PDF de una página.** Un documento A4 listo para llevar a la junta, con
   los KPIs, los tres hallazgos principales y la metodología declarada.
5. **Agenda una demo de 20 minutos.** El diagnóstico es la puerta de entrada; la
   implementación conecta el histórico completo y activa el pronóstico con modelos.

📄 **[Ver el diagnóstico de ejemplo (Ferretería Demo)](docs/assets/diagnostico-ferreteria-demo.pdf)**

## Qué hace el producto hoy

| Capacidad | Qué obtiene el negocio |
|---|---|
| **3 KPIs ejecutivos en MXN** | *Capital liberable* (capital dormido en SKUs de baja rotación), *ventas recuperables/mes* con reabasto inteligente y *quiebres evitados/mes* (SKUs críticos y venta en riesgo). |
| **Dashboard operativo** | Alertas del día, tabla de reposición con cantidad sugerida y confianza, y botón **Exportar** para descargar el mismo diagnóstico en PDF. |
| **Onboarding CSV/Excel** | Arrastrar el archivo, mapear columnas con ayuda, previsualizar cinco filas y validar. Acepta `.csv`, `.xlsx` y `.xls`; lee la primera hoja y convierte todo al mismo pipeline. |
| **Asistente conversacional** | Responde en español preguntas como *«¿cuánto debo pedir de la pintura blanca en la sucursal norte?»* con cifras reales del panel. |
| **Diagnóstico PDF de 1 página** | ReportLab local, sin recursos remotos, con la marca CABAL y el endoso «por Soberana IA», y llamado a agendar demo. |

### Política del asistente: demo vs. tenant privado

- **Demo (`demo` / `BIZ-001`):** el chat está habilitado y muestra el badge
  **«Demostración con datos de ejemplo»**.
- **Tenant privado:** el cuadro de pregunta se oculta y se muestra **«Asistente disponible
  en fase de implementación»**. El chat por tenant todavía no forma parte del producto.

## Fase piloto vs. producto disponible

Queremos ser honestos sobre qué está listo y qué se valida en un piloto:

| Pieza | Estado real |
|---|---|
| Diagnóstico de 1 página y dashboard | **Disponible.** Los tres KPIs son *model-free*: medias móviles de 7/30/90 días y razones de cobertura sobre el panel. Se generan al instante con un CSV recién ingerido, sin reentrenar. |
| Onboarding CSV/Excel y PDF | **Disponible** para cualquier negocio que pueda exportar ventas y stock. |
| Pronóstico de demanda (XGBoost p10/p50/p90) | **Piloto.** Entrenado y evaluado con holdout temporal sobre datos sintéticos; se activa al conectar el histórico completo del cliente. |
| Recomendación de reabasto | **Piloto.** Punto de pedido y cantidad a partir del pronóstico, lead time, stock y nivel de servicio objetivo (95 %; fill rate simulado 89.19 %). |
| Monitoreo de deriva (PSI + KS) | **Piloto.** Reporte reproducible; umbrales y operación continua se ajustan con el cliente. |
| Agente conversacional | **Demo / fase de implementación.** Offline determinista por defecto; el modo LLM es opcional y cae al modo offline ante cualquier fallo. |

**Heurísticas vs. modelos:** el diagnóstico comercial usa heurísticas de rotación y
cobertura, no el modelo de pronóstico. El PDF lo dice explícitamente («el pronóstico con
modelos se activa al conectar el histórico completo»). Las métricas del apéndice
corresponden al modelo, no a los KPIs del PDF.

El diagnóstico analiza por defecto los **últimos 12 meses**; el pipeline de pronóstico
conserva su historia más larga. **Ventas recuperables** son las ventas no atendidas por
quiebres observados en los últimos 30 días, no la necesidad normal de reabasto.

## Inicio rápido

Requisitos: Python 3.12, Node 22+ para el frontend y Docker solo si quieres el paquete
completo en un contenedor.

```bash
# 1. Backend
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"

make data      # dataset sintético determinístico (seed 42)
make train     # entrena, backtest e impacto; escribe artifacts/
make test      # suite completa
make serve     # FastAPI en http://127.0.0.1:8000

# 2. Diagnóstico de una página
make diagnostico DIAG_BUSINESS=demo DIAG_NAME="Ferretería Demo"
# → output/diagnostico-ferreteria-demo-YYYYMMDD.pdf

# 3. Frontend (Vite en :5173, proxy /api → :8000)
make frontend-install
make frontend-dev

# 4. Producto completo en un contenedor (nginx + FastAPI, :8080)
docker compose up --build
# → http://localhost:8080
```

También puedes construir y ejecutar la imagen directamente:

```bash
docker build -t cabal-reabasto-inteligente:local .
docker run --rm -p 8080:8080 cabal-reabasto-inteligente:local
```

### Demo pública

La demo de ferretería se despliega con el [Blueprint de Render](render.yaml): un solo
contenedor, HTTPS, health check `/health` y modo lectura (`MLFC_ALLOW_INGEST=false`).
La guía paso a paso, el dominio activo `cabal.soberanaia.com` y lo que se necesita de la
cuenta están en [docs/DEPLOY.md](docs/DEPLOY.md). El contenedor respeta el puerto `PORT` que
inyecta el host (Render, Cloud Run, Railway o Fly.io).

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/llogaran/asviin-ml-forecasting)

> **Nota de reproducibilidad:** `make data` y `make train` están pensados para ejecutarse
> desde la raíz del repositorio y reescriben `data/` y `artifacts/`. El contenedor no
> entrena: copia el dataset y los artefactos ya comprometidos.

## Seguridad y despliegue

- **Demo público de solo lectura.** Con `MLFC_ENV=production`, `MLFC_ALLOW_INGEST` queda en
  `false` por defecto: `POST /api/v1/ingest` responde `403`. El demo (`demo`/`BIZ-001`) se
  consulta sin credenciales.
- **Lecturas de tenant en producción.** Configura `MLFC_API_KEY` y exige el header
  `X-API-Key`. Sin llave, las lecturas de un tenant real (summary, recomendaciones y PDF)
  responden `403`; `demo`/`BIZ-001` siguen abiertos.
- **Limitación de una sola llave.** Hoy hay una única API key global: no hay RBAC,
  aislamiento por tenant ni rate limiting por cliente. Rótala y mantenla solo en el
  servidor o en el proxy; nunca en el frontend. El aislamiento multi-tenant es trabajo
  pendiente del piloto.
- **CORS cerrado por defecto.** `MLFC_CORS_ORIGINS` está vacío (mismo origen); no se
  habilita el comodín. Si sirves el frontend desde otro dominio, declara el origen exacto.
- **Sin datos reales de clientes.** Todo el dataset es sintético y determinístico. No hay
  `.env`, credenciales, respaldos ni información personal en el repositorio.
- **Sin descargas remotas de logotipos.** La marca se dibuja localmente; no se aceptan
  URLs de imagen en CLI, PDF ni API (mitigación de SSRF).
- **Ingesta aislada.** Cada archivo validado se guarda en `data/tenants/<business_id>/`;
  en el contenedor esa ruta es la única escritura de runtime.

## Apéndice técnico (cifras reales del repositorio)

Dataset sintético de ferretería, determinístico (`seed=42`, 1,096 días): 20 SKUs (6
insumos, 14 vendibles; 5 kits con receta), 3 sucursales, 60 series diarias y 65,760
filas. Periodo **2023-01-01 → 2025-12-31**. Calidad del panel: 52.28 % de serie-días sin
venta, 2,206 serie-días con quiebre, 0 llaves duplicadas y 0 stock negativo.

**Backtest del modelo global** (holdout temporal de 28 días, 2025-12-04 → 2025-12-31,
1,680 filas, 60 series; unidades tras invertir `log1p`):

| Modelo | WAPE | MAE | MASE | Cobertura p10–p90 |
|---|---:|---:|---:|---:|
| **CABAL (XGBoost p50)** | **0.4911** | **1.8477** | **0.7251** | **81.79 %** |
| Naive estacional | 0.6772 | 2.5481 | 1.0000 | — |
| Croston/SBA | 0.5900 | 2.2200 | — | — |

El modelo reduce el WAPE **27.5 %** frente al naive estacional y **16.8 %** frente a
Croston/SBA. MASE se escala con el MAE del naive en el mismo holdout.

**Impacto en reabasto** (simulación determinística sobre el holdout, 60 series, política
de revisión periódica con 95 % de nivel de servicio y 7 días de revisión):

| Indicador | Con pronóstico | Con naive | Mejora |
|---|---:|---:|---:|
| Días con quiebre | **117** | 140 | **−16.4 %** |
| Nivel de servicio (fill rate) | **89.19 %** | 87.31 % | **+1.88 pp** |
| Inventario promedio (unidades) | **51.17** | 51.88 | **−1.37 %** |

> Estas cifras validan el pipeline sobre datos sintéticos; no son una garantía de
> producción ni sustituyen un piloto con datos reales del cliente.

**Diagnóstico de ejemplo:** [`docs/assets/diagnostico-ferreteria-demo.pdf`](docs/assets/diagnostico-ferreteria-demo.pdf)
(1 página, Ferretería Demo / BIZ-001). Fue generado con `make diagnostico` y usa
heurísticas, no el modelo.

### Stack y estructura

`Python 3.12` · `pandas` / `numpy` · `XGBoost` (regresión por cuantiles) · `FastAPI` /
`Pydantic` · `ReportLab` · `PSI` + `KS` · `pytest` / `ruff` · `Vue 3` / `Vuetify 3` /
`Pinia` / `Vite` · `nginx` · `Docker` · `GitHub Actions`.

```text
src/
├── api/               FastAPI + /api/v1 (ingest, diagnóstico, PDF, chat)
├── diagnosis/         KPIs ejecutivos model-free
├── reports/           PDF de una página (ReportLab)
├── pipelines/         generador sintético, ETL, features, entrenamiento, ingesta
├── monitoring/        deriva PSI/KS
├── agent/             asistente en español
└── data_contracts/    esquema canónico y validadores
frontend/              SPA Vue 3: onboarding, dashboard y asistente
docs/                  contrato de datos, arquitectura, decisiones y assets
artifacts/             modelo, registry, backtest e impacto
output/                PDFs generados (regenerables)
```

Más detalle: [`docs/DATA_CONTRACT.md`](docs/DATA_CONTRACT.md) (esquema y mapeo),
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) (arquitectura y operación),
[`docs/DECISIONS.md`](docs/DECISIONS.md) (ADRs), [`docs/METODOLOGIA.md`](docs/METODOLOGIA.md)
(fórmulas, límites y por qué el LLM no calcula los KPIs) y [`docs/BRAND.md`](docs/BRAND.md)
(marca: CABAL es el producto; Soberana IA es la empresa que lo desarrolla).

## Privacidad y licencia

- Dataset **100 % sintético**, generado a partir de reglas de negocio documentadas. Sin
  datos reales, credenciales ni información personal.
- Código bajo licencia **MIT** — ver [LICENSE](LICENSE).
