# CABAL — Brand Book y sistema de marca

**Producto:** CABAL — Reabasto Inteligente
**Empresa:** Soberana IA
**Consultor / fundador:** Antonio García Castillo
**Mercado:** PyMEs comerciales e industriales de México (5–30 MDP anuales)
**Vigencia:** diciembre 2026
**Estado:** identidad aprobada; registro marcario pendiente de verificación formal.

> **Este documento es la fuente de verdad de la marca.** Los demás documentos del repo
> enlazan aquí en lugar de repetir la estrategia. Si hay conflicto entre un copy suelto y
> este documento, manda este documento.

---

## 1. Estrategia y supuestos operativos

1. **Operación unipersonal:** la marca debe ejecutarse sin agencia ni equipo de diseño;
   herramientas: Figma/Canva, Google Fonts y ReportLab.
2. **Entorno real del cliente:** Windows de versiones anteriores, Android de gama media,
   mostrador con luz solar directa e impresoras láser blanco y negro.
3. **Foso percibido:** el cliente no compra "redes neuronales"; compra no perder ventas de
   mostrador y no tener capital inmovilizado en producto que no rota.

**Promesa comercial:** *El inventario exacto. Tu dinero en su lugar.*

---

## 2. Arquitectura de marca: endosada flexible

CABAL es la herramienta; **Soberana IA** es la empresa que la desarrolla.

| Uso | Firma |
|---|---|
| Producto | **CABAL** |
| Endoso estándar | **por Soberana IA** |
| Web / PDF / app | CABAL en primer plano; "por Soberana IA" en segundo plano |
| White-label con aliados CONTPAQi/Microsip | `POWERED_BY_LABEL = "para [Aliado]"` o se apaga por configuración |
| Repo interno | `asviin-ml-forecasting` (nombre interno; no se renombra sin aprobación) |

Regla: **Soberana IA no es el nombre del producto**. Nunca se presenta a CABAL como
"Soberana IA Reabasto" ni se pone el logo de Soberana IA por delante de CABAL en la
superficie comercial.

---

## 3. Naming

### CABAL (nombre oficial)

- **Territorio:** criterio y exactitud económica.
- **Significado:** ajustado a peso y medida; "cuentas cabales" = orden, honradez y precisión
  en el dinero.
- **Fonética:** dos sílabas, consonantes duras C-B-L; se dicta por teléfono sin ambigüedad
  B/V, C/S/Z, LL/Y ni H muda.
- **Por qué funciona:** le habla al dueño de 40–60 años sin sonar a "startup"; escala a
  módulos hermanos (CABAL Cobranza, CABAL Flujo).
- **Riesgo:** marca en desuso entre jóvenes; se compensa con la promesa financiera.

### Scorecard resumido

| Candidato | Fonética | Memorabilidad | Diferenciación | Escalabilidad | White-label | Total /25 |
|---|---:|---:|---:|---:|---:|---:|
| **CABAL** | 5.0 | 5.0 | 4.5 | 5.0 | 5.0 | **24.5** |
| ESTIBA | 5.0 | 4.5 | 4.0 | 4.0 | 4.5 | 22.0 |
| PAUTA | 4.5 | 4.0 | 3.5 | 4.5 | 4.0 | 20.5 |
| ALTIRO | 4.5 | 5.0 | 4.5 | 2.5 | 3.0 | 19.5 |
| AFORO | 4.5 | 3.5 | 3.5 | 4.0 | 4.0 | 19.5 |
| COMPÁS | 4.0 | 4.0 | 3.0 | 4.0 | 4.0 | 19.0 |
| BASTIÓN | 4.0 | 3.5 | 3.5 | 3.5 | 4.0 | 18.5 |
| HOLGURA | 2.5 | 3.5 | 4.0 | 3.5 | 3.5 | 17.0 |

### Verificación legal y dominios

- **IMPI / MARCANET:** buscar `CABAL` por fonética en clases **09** (software) y **42**
  (SaaS/consultoría). Pendiente de confirmación formal.
- **Dominio activo:** `cabal.soberanaia.com` (CNAME a Render, TLS verificado).
  Alternativas de registro: `cabal.mx`, `cabalapp.mx`, `softwarecabal.mx`.
- **Respaldo interno:** `https://soberana-reabasto-demo.onrender.com`; el nombre del
  servicio Render es interno y no es la marca comercial.

---

## 4. Identidad visual

### Dirección: "Confianza financiera y criterio operativo"

Sobria, ejecutiva y pragmática. No es un SaaS de neón morado ni un ERP gris noventero.
Referencias: etiquetas térmicas, hojas de balance, acero galvanizado, mostradores de
distribución y gráficos de barras sólidos.

### Paleta funcional

| Rol | Nombre | HEX | RGB | Uso |
|---|---|---|---|---|
| Primario | Azul Petróleo Profundo | `#0F2537` | 15, 37, 55 | Cabeceras, texto de marca, barra superior |
| Acción | Azul Cobalto Funcional | `#1D63ED` | 29, 99, 237 | Botones, enlaces, foco, isotipo |
| Fondo base | Blanco Puro | `#FFFFFF` | 255, 255, 255 | PDF, app, superficies |
| Fondo contenedor | Gris Superficie | `#F4F6F8` | 244, 246, 248 | Tarjetas KPI y paneles |
| Bordes | Gris Acero Tenue | `#D0D7DE` | 208, 215, 222 | Líneas y contornos |
| Texto primario | Carbón Asfalto | `#1C2128` | 28, 33, 40 | Cuerpo y cifras |
| Texto secundario | Gris Pizarra | `#57606A` | 87, 96, 106 | Metadatos, notas, subtítulos |

**Semáforo de severidad (WCAG AAA y B/N):**

| Estado | HEX | Fondo tarjeta | Uso |
|---|---|---|---|
| Crítico | `#CF222E` | `#FFEBE9` | Quiebre inminente / venta perdida |
| Alerta / dormido | `#BF8700` | `#FFF8C5` | Capital dormido / baja rotación |
| Oportunidad / salud | `#1A7F37` | `#DAFBE1` | Ventas recuperables / stock sano |

En blanco y negro, la severidad se refuerza con **icono + forma + texto**, nunca solo color.

### Tipografía

| Elemento | Fuente | Peso / tamaño | Detalle |
|---|---|---|---|
| Logotipo / cifras KPI | **Plus Jakarta Sans** | 700 | Números tabulares, tracking cerrado |
| Títulos de sección | Plus Jakarta Sans | 600 | Mayúsculas, tracking +0.5 |
| Cuerpo / tablas | **Inter** | 400 / 500 | `tnum` para alinear montos al centavo |
| Nota legal | Inter | 400, 7.5 pt | Gris pizarra |

Los TTF estáticos viven en `src/reports/fonts/` (licencias OFL incluidas) y la web usa
Google Fonts con fallback `system-ui`.

### Logotipo: "El Fulcro / Balance Cabal"

- Isotipo: dos barras horizontales de ancho desigual (demanda y existencia) sobre un pivote
  triangular sólido; equilibrio exacto.
- Favicon: **C** geométrica cortada por una barra de nivel.
- Versión monocroma: negro puro sobre transparente, sin sombras ni degradados.
- Prohibido: cerebros, robots, nodos, cohetes, hexágonos, degradados violetas.

Assets:

- `docs/assets/cabal-logo.svg` — horizontal, color.
- `docs/assets/cabal-logo-mono.svg` — monocromo.
- `frontend/public/favicon.svg` — isotipo/favicon.
- `frontend/public/og-image.png` — 1200×630 para WhatsApp/LinkedIn.

### Aplicaciones

**PDF A4 (diagnóstico):**

```
CABAL                                          02/12/2026 · 14:17
por Soberana IA

DIAGNÓSTICO DE SALUD DE INVENTARIO
Ferretería Demo
Periodo analizado: 2023-01-01 a 2025-12-31
```

- CABAL 20 pt Bold `#0F2537`; endoso 8 pt `#57606A`.
- Tres tarjetas KPI horizontales con fondo semáforo y cifra principal en MXN.
- Footer: `Generado por CABAL · por Soberana IA · soberanaia.com`.

**App web:** barra superior CABAL con endoso "por Soberana IA"; tema Vuetify con los HEX
anteriores; tipografía Plus Jakarta/Inter; tarjetas KPI con fondo semáforo.

**WhatsApp/LinkedIn:** fondo Azul Petróleo, CABAL + tagline, captura real del PDF y endoso
"por Soberana IA". Link objetivo `cabal.soberanaia.com`.

**White-label:** el aliado ocupa la esquina superior derecha; el endoso cambia a
"CABAL · Implementado por [Aliado]" o se apaga por configuración.

---

## 5. Voz y tono

| CABAL ES | CABAL NO ES |
|---|---|
| Clara y práctica: pesos, semanas de stock, cajas, piezas | Futurista/mágica: "la magia de la IA" |
| Rigurosa y económica: capital de trabajo, costo de oportunidad, flujo | Tech-bro: "escalabilidad exponencial", "revolucionar paradigmas" |
| Cercana y respetuosa con el comerciante | Académica: WAPE, Poisson, backtesting frente al cliente |

### Seis reescrituras de referencia

1. **PDF:** "Diagnóstico de Salud de Inventario: Capital Dormido y Riesgo de Quiebre en
   Mostrador." (no "Machine Learning").
2. **WhatsApp:** "Alerta CABAL: la Pintura blanca 4L (sucursal Norte) se agota hoy. Pide 52
   piezas para no frenar la venta del fin de semana."
3. **LinkedIn:** "Tu ERP te dice cuántas carretillas tienes en bodega; no te dice que llevas
   14 semanas sin vender una sola. Eso son $35,000 pesos estancados."
4. **Correo a despacho:** "Herramienta para tus clientes de CONTPAQi: identificar inventario
   sin rotación antes del cierre fiscal."
5. **Chat:** "Te sugiero pedir 480 piezas de sellador. Al ritmo de venta de este mes y con
   el proveedor tardando 5 días, el stock actual te rinde hasta el jueves."
6. **Garantía:** "Si en 60 días CABAL no identifica ahorros o ventas protegidas equivalentes
   a lo que pagaste, cancelamos el mes 3 y te reembolsamos el mes 2."

### Regla de honestidad técnica

- **Diagnóstico rápido:** auditoría de rotación y cobertura con histórico contable; **no** se
  presenta como modelo de ML.
- **Piloto 90 días:** pronóstico estacional calibrado a proveedores.
- Nunca prometer "IA mágica"; vender auditoría rigurosa de compras y dinero.

---

## 6. Implementación y checklist

- [x] Brand book único en `docs/BRAND.md`.
- [x] Paleta y tipografía aplicadas a app/PDF.
- [x] PDF con CABAL + "por Soberana IA", tarjetas semáforo y cifras MXN.
- [x] App con tema CABAL, barra superior y OG/favicon.
- [x] README/docs con CABAL como producto y Soberana IA como empresa.
- [ ] Verificación formal IMPI clases 09/42.
- [x] Dominio `cabal.soberanaia.com` (CNAME a Render) y TLS.
- [x] Banner LinkedIn 1584×396 y 1128×191.
- [x] Partner Kit para agencias (PDF + plantillas editables).
- [ ] Firma de correo HTML.
- [ ] Prueba del teléfono, prueba de 10 segundos y prueba del sol.

### Activos mínimos

| Activo | Especificación | Ubicación |
|---|---|---|
| Logo horizontal | SVG color + monocromo | `docs/assets/cabal-logo*.svg` |
| Favicon | SVG + PNG 512 | `frontend/public/favicon.svg` |
| Open Graph | 1200×630, <250 KB | `frontend/public/og-image.png` |
| PDF | ReportLab, A4, 1 página | `src/reports/pdf.py` |
| Tipografías | TTF estáticos + OFL | `src/reports/fonts/` |
| Banner LinkedIn personal | PNG 1584×396, <250 KB | `docs/assets/cabal-linkedin-cover-1584x396.png` |
| Banner LinkedIn página | PNG 1128×191, <250 KB | `docs/assets/cabal-linkedin-page-1128x191.png` |
| Partner Kit agencias | PDF 8 páginas + DOCX | `docs/partners/` |
| Firma correo | HTML responsivo | pendiente |

---

## 7. Resumen ejecutivo

1. **Arquitectura:** endosada flexible; CABAL producto, Soberana IA empresa.
2. **Nombre:** CABAL; tagline **"El inventario exacto. Tu dinero en su lugar."**
3. **Visual:** Azul Petróleo `#0F2537`, Cobalto `#1D63ED`, semáforo y tipografía
   Plus Jakarta Sans / Inter.
4. **Lenguaje:** pesos, rotación y semanas de stock; cero jerga de IA frente al cliente.
5. **Alianzas:** white-label para CONTPAQi/Microsip con endoso conmutable.
6. **Siguiente paso:** verificar CABAL en IMPI 09/42 y preparar el kit de prospección.
