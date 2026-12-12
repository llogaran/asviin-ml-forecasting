# Metodología y confianza — CABAL

**Versión:** 1.0 · diciembre 2026
**Alcance:** diagnóstico ejecutivo de inventario, dashboard y PDF de una página.
**Fuente de verdad de fórmulas:** [`DATA_CONTRACT.md`](DATA_CONTRACT.md) §10 y
[`src/diagnosis/service.py`](../src/diagnosis/service.py).
**Versión ejecutiva de una página:** [`cabal-metodologia-confianza.pdf`](assets/cabal-metodologia-confianza.pdf).

**Ventana del diagnóstico:** por defecto se analizan los **últimos 12 meses** (`DIAGNOSIS_HISTORY_DAYS = 364`). El pipeline de pronóstico conserva su historia más larga; el diagnóstico de 1 página no exige 36 meses al cliente.

---

## 1. La respuesta corta

**Los números del diagnóstico no los calcula un LLM.** Los calcula un motor
determinista en Python/pandas con reglas explícitas. El PDF se dibuja con
ReportLab a partir de esos valores; no se genera texto libre con cifras
inventadas.

- Misma versión del código + mismos datos + mismo corte = mismos KPIs.
- El LLM es opcional y vive en el asistente conversacional; no participa en el
  cálculo de capital dormido, riesgo de quiebre ni ventas recuperables.
- La metodología es **auditable**: las fórmulas están documentadas, el código
  está en el repo y hay pruebas con un panel de números conocidos.
- Es un apoyo a decisiones, **no una auditoría contable** ni una garantía de
  resultados.

---

## 2. Flujo de cálculo

```text
CSV/Excel de ventas y existencias
        ↓
Contrato canónico + validación (fechas, unidades, llaves, signos)
        ↓
Panel diario por (sucursal, producto)
        ↓
Métricas por serie: stock, precio, costo, lead time, medias 7/30/90
        ↓
Agregados: capital dormido, riesgo de quiebre, ventas recuperables
        ↓
PDF de una página + dashboard
```

No hay un paso de “generar números con IA”. Las cifras que salen en el PDF son
las mismas que se pueden recalcular desde el panel con las fórmulas de la
sección 3.

---

## 3. Fórmulas exactas

Notación por serie `(sucursal, producto)` al corte `T`:

- `stock`: último `stock_on_hand`.
- `price`, `cost`: último precio y costo unitario en MXN.
- `lead`: último `lead_time_days` del producto.
- `mean30`: promedio diario de `units_sold` de los últimos 30 días.
- `mean7`: promedio diario de los últimos 7 días.
- `units90`: suma de unidades vendidas en los últimos 90 días.
- `cover`: `stock / mean30` (vacío si `mean30 = 0`).

### 3.1 Capital dormido

Una serie es lenta si:

```text
units90 < 3   OR   cover > 180 días
```

El KPI es:

```text
capital_dormido = Σ (stock × cost)  sobre las series lentas
```

Interpretación: dinero inmovilizado en producto que no rota. No es una
provisión contable ni una sugerencia automática de liquidación; es una señal
para revisar promociones, transferencias o devoluciones.

### 3.2 Riesgo de quiebre

Cada serie tiene su propia ventana de riesgo:

```text
risk_days = lead + 7 días de seguridad
crítica   = mean30 > 0 AND cover < risk_days
```

El monto en riesgo es:

```text
riesgo = Σ max(0, mean30 × risk_days − stock) × price
```

El conteo de SKUs es de **productos únicos**, no de series: si el mismo SKU
está crítico en dos sucursales, cuenta una vez; el monto sí suma las dos.

### 3.3 Ventas recuperables

La proyección a 30 días es un mezcla 70/30:

```text
proyección30 = 30 × (0.7 × mean30 + 0.3 × mean7)
stockout_days_30 = días de los últimos 30 con stockout_flag = 1
recuperables = Σ min(proyección30, stockout_days_30 × mean30) × price
```

La media de 30 días da el nivel; la de 7 días permite que un cambio reciente
mueva el número sin perseguir ruido de un solo día. El **cap** en la proyección
evita que la pérdida estimada supere la demanda esperada.

**Importante:** “ventas recuperables” no es la necesidad normal de reabasto
(`proyección30 − stock`). Esa segunda cifra es un requerimiento de compra y
puede ser mucho mayor que el riesgo de quiebre; usarla como “ventas” era el
error de definición que corregimos.

### 3.4 Métricas derivadas

| Métrica | Fórmula | Uso |
|---|---|---|
| Días de cobertura | `stock / mean30` | Alertas y hallazgos |
| Pedido sugerido | `max(0, mean30 × (lead + 7 + 7) − stock)` | Tabla de reabasto y PDF |
| Score de regularidad | `50 + 45 × regularidad`, acotado a 50–95% | Payload interno de recomendaciones |
| Regularidad | proporción de las últimas 8 semanas con al menos una venta | Score de regularidad |
| Patrón de fin de semana | `mean(fin de semana) / mean(entre semana) − 1` | Hallazgo si ≥ +10% |
| Tendencia mensual | `mean(últimos 30d) / mean(30d previos) − 1` | Hallazgo si ≥ ±10% |

El “score de regularidad” **no es un intervalo de confianza estadística**; es una señal heurística de consistencia semanal. Por eso el PDF ya no lo muestra como “Confianza”.

Los umbrales viven como constantes en `src/diagnosis/service.py`. Cambiarlos es
una decisión de negocio y debe reflejarse en `DATA_CONTRACT.md` §10.

---

## 4. Qué se valida antes de calcular

El contrato canónico rechaza o marca:

- fechas inválidas o fuera de orden;
- columnas obligatorias faltantes y tipos incorrectos;
- llaves duplicadas o productos/sucursales inexistentes;
- cantidades negativas, precios/costos inválidos y stock negativo;
- unidades no reconocidas o `business_id` con formato inválido;
- archivos vacíos, sin encabezados o con filas incompletas.

Las reglas detalladas y el comportamiento ante datos sucios están en
[`DATA_CONTRACT.md`](DATA_CONTRACT.md). La filosofía es: **no inventar un
resultado silencioso**; si el panel no es usable, se responde con un error
explícito (422/404/503), no con un número plausible pero falso.

---

## 5. Por qué es confiable (y qué no significa)

### Evidencia

1. **Código determinista:** `DiagnosisService` usa pandas, no un modelo
   generativo. No hay temperatura, muestreo ni prompt en la ruta de KPIs.
2. **Fórmulas públicas:** están en este documento, en `DATA_CONTRACT.md` §10 y
   en el docstring del servicio.
3. **Pruebas con números conocidos:** el fixture de `tests/conftest.py` tiene un
   panel pequeño con series sanas, lentas y muertas; `tests/test_diagnosis.py`
   verifica los KPIs al peso.
4. **Pruebas de contrato y PDF:** el PDF se valida (una página, tamaño, textos,
   KPIs) con `tests/test_pdf.py`; la suite completa y el build corren en CI.
5. **Trazabilidad:** el PDF declara la metodología, el periodo y la fecha de
   generación; el dashboard expone el mismo `business_id` y el mismo corte.
6. **Reproducibilidad:** el dataset sintético es determinista (semilla 42) y
   `make data && make train` reconstruye datos y artefactos.

### Lo que “confiable” NO significa

- No es una auditoría de estados financieros.
- No garantiza que la decisión de compra sea óptima: es un apoyo.
- No corrige un inventario físico mal capturado.
- No prueba causalidad; describe rotación y cobertura.
- No sustituye el criterio del dueño ni la revisión del consultor.

---

## 6. Dónde entra la IA (y dónde no)

| Componente | ¿Usa IA/LLM? | Qué hace |
|---|---:|---|
| Diagnóstico de 1 página | **No** | pandas + reglas + ReportLab |
| Dashboard de KPIs | **No** | mismas fórmulas del servicio |
| Asistente conversacional | **Opcional** | LLM que interpreta la pregunta y llama herramientas; si falla, responde offline |
| Pronóstico del piloto | **Sí** | XGBoost/Prophet/Croston sobre el histórico, con backtest |
| Drift / monitoreo | No/MLOps | PSI/KS y reportes; no cambia los KPIs del PDF |

**La IA no es el cálculo.** En el diagnóstico inicial, la IA no toca las cifras.
En el piloto, los modelos de pronóstico agregan una capa de planificación; se
evalúan con WAPE/MASE/cobertura y se calibran con el cliente.

El asistente, cuando usa LLM, no calcula los KPIs: consulta herramientas
deterministas y redacta. Si el LLM no está disponible, el agente cae a un modo
offline con la misma data.

---

## 7. Comparación honesta con SQL + Power BI

**Sí, se puede hacer en SQL y Power BI.** De hecho, el motor hace agregaciones
equivalentes. La diferencia no es “CABAL vs SQL”, es **servicio empaquetado vs
tablero a medida**.

| Necesidad | SQL + Power BI | CABAL |
|---|---|---|
| Calcular medias, cobertura y capital dormido | Sí, con analista y definiciones propias | Sí, con fórmulas versionadas |
| Validar el número | Depende del query y del modelo | Código y contrato auditables |
| Entregar un diagnóstico al dueño en 48 h | Requiere construir dashboard/PDF | Ya viene el PDF de 1 página |
| Cliente sin equipo de datos | Difícil de sostener | Servicio gestionado |
| Exploración libre y visualizaciones | Excelente | No compite con eso |
| Cambios de umbral | Cambia el query | Constante documentada y versión |
| Costo operativo | Horas de analista/BI | Servicio recurrente con soporte |

**Cuándo usar SQL/Power BI:** si el cliente ya tiene un equipo de datos, un
data warehouse y quiere explorar por su cuenta. **Cuándo usar CABAL:** si el
dueño necesita una decisión en pesos, sin contratar un equipo de datos, y la
agencia quiere un servicio recurrente con marca propia.

Los dos pueden convivir: CABAL entrega el diagnóstico estandarizado y el PDF;
Power BI sigue siendo la capa de exploración del cliente.

---

## 8. Cómo auditarlo en 15 minutos

1. Toma un CSV de prueba y pide el diagnóstico de CABAL.
2. Elige 2–3 SKUs con historia conocida.
3. Recalcula a mano o en SQL: `mean30`, `cover`, `risk_days`, `capital dormido`.
4. Compara contra el PDF/dashboard.
5. Revisa el código de `src/diagnosis/service.py` y las pruebas de
   `tests/test_diagnosis.py`.

Si un número no cuadra, el problema es localizable: dato, fórmula o umbral. No
hay una “caja negra” que impida explicar la diferencia.

---

## 9. Limitaciones declaradas

- **Heurísticas, no causalidad.** Una media móvil describe; no explica por qué
  cambió la demanda.
- **Datos de inventario imperfectos.** Si el stock está mal capturado, el KPI
  hereda ese error.
- **Quiebres censurados.** Un cero de ventas puede ser “no se vendió” o “no
  había stock”; el panel usa `stockout_flag` cuando existe, pero no adivina.
- **`stockout_flag` faltante.** Si el export del cliente no trae esa columna,
  “ventas recuperables” se reporta en 0; no se inventa una pérdida. La ingesta
  puede marcarla cuando detecta stock agotado con venta.
- **Estacionalidad limitada.** El diagnóstico inicial detecta patrones simples;
  el piloto calibra modelos con más historia.
- **Umbrales de negocio.** 3 ventas/90 días, 180 días de cobertura y 7 días de
  seguridad son decisiones explícitas, no verdades universales.
- **Sin promesa de resultado.** El valor es mejorar la decisión, no garantizar
  un ahorro.

---

## 10. Evidencia técnica en el repo

- [`src/diagnosis/service.py`](../src/diagnosis/service.py): cálculo y umbrales.
- [`docs/DATA_CONTRACT.md`](DATA_CONTRACT.md) §10: fórmulas y semántica.
- [`docs/SPEC.md`](SPEC.md): contrato de API y modelo.
- [`tests/test_diagnosis.py`](../tests/test_diagnosis.py): KPIs con panel conocido.
- [`tests/test_pdf.py`](../tests/test_pdf.py): PDF, textos y una página.
- [`tests/test_ingest.py`](../tests/test_ingest.py): CSV, validación y errores.

**Comandos de verificación:**

```bash
make test
make diagnostico DIAG_BUSINESS=demo DIAG_NAME="Ferretería Demo"
```

**Declaración final:** CABAL es un producto de análisis determinista con una
capa de IA para eficiencia y conversación. No es un LLM adivinando cifras.
