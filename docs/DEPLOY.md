# Desplegar la demo pública de CABAL

Objetivo: una URL HTTPS estable, sin login, con el catálogo demo de ferretería y el
diagnóstico PDF de **CABAL — Reabasto Inteligente** (producto de **Soberana IA**). El
contenedor ya sirve SPA + API; Render solo lo ejecuta. La identidad y la voz de la marca
están en [`BRAND.md`](BRAND.md).

## Estado actual

- **Demo activa:** <https://cabal.soberanaia.com>
- **Respaldo interno:** <https://soberana-reabasto-demo.onrender.com>
- Servicio Render: `soberana-reabasto-demo` (`srv-dc8aihlg1s2s7398s510`) — nombre interno
  heredado; **no se renombra** para no romper la demo activa.
- Plan: **Free** (se duerme tras ~15 min sin tráfico; primera visita ~30–60 s).
- Commit del deploy inicial: `a667116`; rebrand CABAL desplegado: `2c83c14`; último ajuste de PDF/toolbar: `f99eb03`.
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
5. Al terminar, la URL es:
   `https://cabal.soberanaia.com` (la URL `*.onrender.com` queda como respaldo).
6. Verificar:
   - `/` carga el dashboard de Ferretería Demo.
   - `/health` responde `{"status":"ok"}`.
   - `/docs` muestra OpenAPI en español.
   - `/api/v1/diagnosis/summary?business_id=demo` responde 200.
   - `POST /api/v1/ingest` responde **403** (demo read-only).

## Dominio propio `cabal.soberanaia.com`

La demo vive en Render, pero la marca debe quedar en el subdominio. Son dos pasos:
primero Render acepta el dominio; después el DNS lo apunta.

### 1. Agregar el dominio en Render

1. Abre el servicio `soberana-reabasto-demo` en Render.
2. **Settings → Custom Domains → Add Custom Domain**.
3. Escribe `cabal.soberanaia.com` y guarda.
4. Render mostrará el destino CNAME que debes usar; normalmente:
   `soberana-reabasto-demo.onrender.com`.

No cambies el nombre interno del servicio: la URL `*.onrender.com` sigue funcionando
como respaldo mientras propagas el DNS.

### 2. Crear el CNAME en el DNS de `soberanaia.com`

| Campo | Valor |
|---|---|
| Tipo | `CNAME` |
| Nombre / Host | `cabal` |
| Destino / Value | `soberana-reabasto-demo.onrender.com` |
| TTL | Automático / 300 s |
| Proxy | **DNS only** (si es Cloudflare) |

Reglas:

- El nombre es **solo `cabal`**, no `cabal.soberanaia.com` completo y no `@`.
- No crees un registro `A` ni `AAAA` para `cabal`; el CNAME es el único registro.
- Si ya existe un registro con el nombre `cabal` (A, AAAA o CNAME viejo), bórralo antes.
- En Cloudflare, el interruptor naranja debe quedar **gris (DNS only)** hasta que Render
  emita el certificado. Si después quieres proxy, usa SSL/TLS **Full (strict)**.
- Espera la propagación (normalmente 1–10 min; puede tardar más por TTL).

### 3. Dónde se edita según tu proveedor

- **Cloudflare:** dominio → **DNS → Records → Add record** → Type `CNAME`, Name `cabal`,
  Target `soberana-reabasto-demo.onrender.com`, Proxy **DNS only** → Save.
- **GoDaddy:** dominio → **DNS → Add New Record** → Type `CNAME`, Host `cabal`, Points to
  `soberana-reabasto-demo.onrender.com`, TTL 1 hour → Save.
- **Namecheap:** **Advanced DNS → Add New Record** → Type `CNAME Record`, Host `cabal`,
  Target `soberana-reabasto-demo.onrender.com`, TTL Automatic → Save.
- **Hostinger:** **DNS Zone → Add record** → Type `CNAME`, Name `cabal`, Target
  `soberana-reabasto-demo.onrender.com`, TTL 3600 → Save.
- **Otro panel:** busca “CNAME” en la zona DNS y usa exactamente los cuatro valores de la
  tabla anterior.

### 4. Verificar

```bash
dig +short CNAME cabal.soberanaia.com
# debe mostrar soberana-reabasto-demo.onrender.com

curl -I https://cabal.soberanaia.com
# debe responder HTTP/2 200 y un certificado válido
```

En Render, el dominio debe pasar de “Pending” a **Verified** y mostrar el candado TLS.
Si falla: confirma que no hay un A/AAAA conflicto, que el proxy de Cloudflare está en DNS
only y que el CNAME apunta al hostname exacto del servicio.

### 5. Después de verificar

- Actualizar la URL pública en README, OG y CTA del PDF.
- El CTA del PDF apunta a `https://cabal.soberanaia.com`; la agenda comercial puede ser
  un enlace aparte en la web matriz.
- El correo y el dominio matriz de Soberana IA no se tocan.

## Qué necesito de ti para activarla

- Cuenta de Render conectada a GitHub (o un API key de Render con permisos de
  Blueprint/servicios; no lo pegues en el chat si es de producción: usa un gestor de
  secretos).
- Decisión de plan: **Starter** (recomendado) o **Free** (cold starts).
- Si quieres `cabal.soberanaia.com`, acceso al DNS de `soberanaia.com` para el CNAME.
- Confirmar el texto del CTA si quieres separar “demo” de “agenda”.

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
