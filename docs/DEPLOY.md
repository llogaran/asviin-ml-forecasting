# Desplegar la demo pública de CABAL

Objetivo: una URL HTTPS estable, sin login, con el catálogo demo de ferretería y el
diagnóstico PDF de **CABAL — Reabasto Inteligente** (producto de **Soberana IA**). El
contenedor ya sirve SPA + API; Render solo lo ejecuta. La identidad y la voz de la marca
están en [`BRAND.md`](BRAND.md).

## Estado actual

- **Demo activa:** <https://soberana-reabasto-demo.onrender.com>
- Servicio Render: `soberana-reabasto-demo` (`srv-dc8aihlg1s2s7398s510`) — nombre interno
  heredado; **no se renombra** para no romper la demo activa.
- Plan: **Free** (se duerme tras ~15 min sin tráfico; primera visita ~30–60 s).
- Commit del deploy inicial: `a667116`; rebrand CABAL desplegado: `2c83c14`.
- Verificado en público: `/health` 200, dashboard CABAL, KPIs demo, PDF CABAL de 1 página,
  chat demo e ingesta en **403** (solo lectura).

## Opción recomendada: Render (Blueprint)

1. Crear una cuenta en <https://render.com> con GitHub.
2. **New → Blueprint** → seleccionar `llogaran/asviin-ml-forecasting`.
3. Render lee [`render.yaml`](../render.yaml) y crea el servicio
   `soberana-reabasto-demo` con:
   - `MLFC_ENV=production`
   - `MLFC_ALLOW_INGEST=false` (demo de solo lectura)
   - `MLFC_CORS_ORIGINS` vacío (mismo origen)
   - health check `/health`
   - puerto inyectado por Render (`PORT`)
4. Plan:
   - **Starter (~$7 USD/mes)**: siempre encendido, recomendado para prospectos.
   - **Free**: se duerme tras ~15 min sin tráfico; la primera visita puede tardar
     ~30–60 s. Sirve para pruebas, no para una demo comercial.
5. Al terminar, la URL provisional es:
   `https://soberana-reabasto-demo.onrender.com`
6. Verificar:
   - `/` carga el dashboard de Ferretería Demo.
   - `/health` responde `{"status":"ok"}`.
   - `/docs` muestra OpenAPI en español.
   - `/api/v1/diagnosis/summary?business_id=demo` responde 200.
   - `POST /api/v1/ingest` responde **403** (demo read-only).

## Dominio propio `cabal.soberanaia.com`

1. En Render: **Settings → Custom Domains → Add Custom Domain**.
2. En el DNS de `soberanaia.com` crear:
   - Tipo: `CNAME`
   - Nombre: `cabal`
   - Valor: `soberana-reabasto-demo.onrender.com`
   - Si usas Cloudflare: **DNS only**, no proxy naranja, para que Render emita TLS.
3. Render emite el certificado HTTPS automáticamente.
4. Cuando esté activo, actualizar el README y el CTA del PDF si aplica; el enlace de
   agenda (`https://soberanaia.com/demo`) puede seguir siendo el de ventas.

## Qué necesito de ti para activarla

- Cuenta de Render conectada a GitHub (o un API key de Render con permisos de
  Blueprint/servicios; no lo pegues en el chat si es de producción: usa un gestor de
  secretos).
- Decisión de plan: **Starter** (recomendado) o **Free** (cold starts).
- Si quieres `cabal.soberanaia.com`, acceso al DNS de `soberanaia.com` para el CNAME.
- Confirmar si el CTA del PDF debe apuntar a la app demo o a la agenda
  `https://soberanaia.com/demo`.

## Seguridad de la demo

- No configurar `MLFC_API_KEY` en esta demo pública: el frontend no envía header y las
  lecturas del demo (`demo`/`BIZ-001`) están pensadas para ser abiertas.
- No configurar `MLFC_ALLOW_INGEST=true`: el onboarding debe quedar deshabilitado.
- No hay datos reales: el contenedor lleva solo el dataset sintético de ferretería.
- El chat solo responde con el catálogo demo; en tenants privados la UI lo oculta.
- Para un piloto privado se usa otra instancia con `MLFC_API_KEY` y su propio dominio.

## Alternativas

- **Cloud Run**: funciona igual porque el entrypoint respeta `PORT`; requiere proyecto
  GCP y facturación.
- **Railway/Fly.io**: cualquier host que ejecute el Dockerfile y pase `PORT`.
- **Local**: `docker compose up --build` en `http://localhost:8080`.
