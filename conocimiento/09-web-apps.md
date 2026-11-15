# Web y apps: arquitectura canónica de producción
id: web
resumen: Reglas prescriptivas para crear y mejorar webs y apps (web, móvil, backend, datos, seguridad OWASP 2025, demanda, rendimiento, testing, CI/CD y agentes IA), por fases de producto.

## Cómo usar este pilar
id: uso
resumen: Fuente única de reglas para proyectos web y móviles de Omar; qué manda, cómo se aplica por fases y cómo se verifica.

Fuente: especificación maestra de Omar (16/11/2026), con versiones y OWASP comprobadas contra los registros oficiales ese día.
Aplica a todo proyecto creado con `jarvis nuevo-proyecto --tipo landing|web-app|movil` y a toda sesión o noche de JARVIS sobre ellos.
Orden de precedencia: reglas de seguridad de JARVIS > este pilar > CLAUDE.md del proyecto > preferencias de la sesión.
Cada regla lleva su fase mínima (ver web/fases). Una regla de una fase posterior no se exige antes, salvo que el proyecto la active en su ADR.
Las decisiones de stack son definitivas; desviarse exige un ADR (web/adr) con contexto, alternativa rechazada y controles que sustituyen la regla.

## Fases de producto
id: fases
resumen: Validación, MVP y producción: qué es obligatorio en cada una para no construir infraestructura antes de evidencia.

Campo `fase` en proyectos.json de JARVIS: `validacion` | `mvp` | `produccion`. Se sube de fase con un ADR que cite la evidencia (métrica primaria y criterio de éxito de web/demanda).

| Ámbito | validacion | mvp | produccion |
|---|---|---|---|
| Tipo de proyecto | landing (Astro) | web-app / movil | web-app / movil |
| Reglas de agentes IA, TypeScript estricto, secretos, cabeceras, OWASP A01-A10 aplicables | obligatorio | obligatorio | obligatorio |
| Telemetría privacy-first y consentimiento | obligatorio | obligatorio | obligatorio |
| Unit (Vitest) + lint/format (Biome) + typecheck + secret scan + SCA | obligatorio | obligatorio | obligatorio |
| Playwright E2E del recorrido crítico + axe-core | landing: smoke | obligatorio | obligatorio |
| Lighthouse CI con presupuesto | obligatorio | obligatorio | obligatorio |
| PostgreSQL + Drizzle + RLS + Testcontainers | — | obligatorio si hay datos de usuario | obligatorio |
| Idempotencia, rate limiting en Redis | — | auth y pagos | todo endpoint mutante crítico |
| OpenTelemetry completo, SLOs, error budget | — | logs estructurados + request_id | obligatorio |
| SBOM, preview por PR, migración dry-run, OpenAPI | — | SBOM + preview | obligatorio |
| k6, DAST nightly, visual regression | — | — | obligatorio |
| Terraform, entornos efímeros por PR | — | — | obligatorio |

## Política de versiones
id: versiones
resumen: Versión estable vigente comprobada contra el registro oficial al crear cada proyecto, fijada exacta y registrada en un ADR.

Regla: al crear el proyecto se consulta el registro oficial (npm, nodejs.org, postgresql.org, GitHub releases) y se fija la versión estable vigente exacta (`"next": "16.4.6"`, nunca `^` ni `~`). La comprobación queda en `docs/decisions/0002-versiones.md` con fecha y fuente. Nunca versiones `rc`, `beta`, `canary`, `next` ni `latest` como rango.
Comprobado el 16/11/2026:

| Pieza | Versión | Nota |
|---|---|---|
| Next.js | 16.4.6 | App Router |
| React | 19.3.1 | estable en npm (la especificación decía 19.2) |
| Expo SDK | 58 | la especificación decía 56; RN 0.88.1 |
| Astro | 7.4.x | la especificación decía 5.x |
| Node.js | 26 LTS | LTS activo; 22 LTS termina en abril de 2027 |
| TypeScript | 5.9.3 | la 7.0 (compilador nativo) es estable desde 2026; adopción con ADR cuando Next y Expo la soporten oficialmente |
| PostgreSQL | 18.7 | |
| pgvector | 0.8.7 | |
| Biome | 2.x | |
| Zod | 4.x | |
| Tailwind CSS | 4.x | |
| Vitest | 5.x | |
| Playwright | 1.65.x | |
| Drizzle ORM / Kit | 0.45.x / 0.31.x | |
| tRPC | 11.x | |
| Fastify | 5.x | |
| TanStack Query | 5.x | |
| Turborepo | 2.x | |
Actualización: Renovate agrupa parches semanales; mayores con PR propio, changelog leído y revisión humana. Paquetes publicados hace menos de 7 días no se instalan (`minimum-release-age`).

## Stack web productivo
id: stack-web
resumen: Next.js App Router con React Server Components, TypeScript estricto, Tailwind, shadcn/Radix, TanStack Query, Zustand y Zod; cuándo y por qué.

Usa: Next.js (App Router), React, TypeScript estricto, React Server Components por defecto, Client Components solo con interactividad real, Tailwind CSS, shadcn/ui sobre Radix UI, TanStack Query para estado de servidor, Zustand solo para estado de cliente complejo y local, Zod para validación en frontera.
Justificación: App Router combina RSC, SSR, ISR y streaming; RSC reduce el JavaScript enviado; TanStack Query resuelve caché, revalidación, carga y sincronización; Zustand evita Redux para estado local; Zod valida contratos.
Trade-offs y controles: la frontera servidor/cliente es compleja → `import "server-only"` en todo módulo con secretos o acceso a datos y regla de lint que prohíbe importarlo desde `"use client"`. ISR exige estrategia de revalidación → cada ruta declara `revalidate` o `dynamic` explícito. El estado optimista se reconcilia siempre con la respuesta del servidor y revierte en error.

## Stack de contenido y SEO
id: stack-contenido
resumen: Astro con islas solo para landings, documentación, blogs y marketing; nunca como backend de un SaaS.

Usa Astro (Islands Architecture), islas de React solo donde haya interacción, TypeScript, Zod y Tailwind. Tipo de proyecto `landing` de JARVIS.
Solo para: landing pages, lista de espera, documentación, blogs, marketing, sitios con SEO alto e interactividad acotada.
Prohibido: usar Astro como backend de un SaaS, sesiones de usuario o lógica de negocio. El formulario de lista de espera envía a un endpoint mínimo (función edge o API del producto) con validación Zod, Turnstile y rate limit.

## Stack móvil
id: stack-movil
resumen: Expo con React Native, Expo Router, TanStack Query, Zod, React Hook Form, Reanimated, SecureStore y Notifications; qué se comparte con web y qué no.

Usa: Expo (SDK estable vigente, 58 el 16/11/2026), React Native, TypeScript, Expo Router, TanStack Query, Zod, React Hook Form, Reanimated, Expo SecureStore para datos sensibles, Expo Notifications para push.
Compartir entre web y móvil: contratos, tipos, validación, lógica de dominio, utilidades, configuración, telemetría y reglas de negocio (`packages/contracts`, `packages/telemetry`).
No compartir: componentes de UI complejos, navegación, estilos de plataforma, acceso a hardware, almacenamiento nativo ni permisos.
Tokens en móvil solo en SecureStore; nunca en AsyncStorage. Builds y actualizaciones OTA firmadas (EAS); una actualización OTA nunca cambia permisos nativos.

## TypeScript estricto
id: typescript
resumen: Opciones de compilador obligatorias y construcciones prohibidas, con su excepción controlada.

tsconfig base obligatorio: `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`, `noFallthroughCasesInSwitch`, `forceConsistentCasingInFileNames`, `verbatimModuleSyntax`, `isolatedModules`.
Prohibido: `any`, `as unknown as`, `@ts-ignore`, tipos implícitos en límites de módulo y exportar tipos internos de infraestructura.
Excepción: `@ts-expect-error` y `biome-ignore` solo con comentario `-- motivo: <por qué> · revisar: AAAA-MM-DD`; CI falla si la fecha ha pasado.

## Backend y motores Python
id: backend
resumen: Monolito modular en Node.js LTS con Fastify, Drizzle y PostgreSQL; los motores de cálculo en Python como servicio interno.

Usa: Node.js LTS activo (26), monolito modular, Fastify (HTTP), Drizzle ORM + Drizzle Kit (migraciones), PostgreSQL 18.7, Redis 8.x (caché, rate limit, colas ligeras), pgmq para colas en la propia base, almacenamiento S3-compatible para archivos, Docker multi-stage, Fly.io para backend con estado, Cloudflare para DNS, CDN, WAF y bots, Vercel solo para el frontend Next.js.
Temporal solo para workflows duraderos y complejos demostrados. Bun solo con ADR.
Prohibido por defecto: microservicios; serverless para procesos largos, colas pesadas, conexiones persistentes a PostgreSQL o cargas con estado. Edge/serverless solo para renderizado, APIs de lectura, webhooks ligeros, transformaciones, personalización de borde y validación temprana.
Excepción motores Python (decisión de Omar, 16/11/2026): el cálculo de dominio de INGENIA-BC3, PipeSense, FatigueTwin y similares sigue en Python como servicio interno FastAPI. Controles: sin acceso público (solo red privada de Fly.io), lo llama únicamente `apps/api` a través de `packages/integrations`; contrato OpenAPI 3.1 generado por FastAPI y validado en el lado TypeScript con Zod; tests propios (pytest) y de contrato en CI; mismo formato de errores (web/api) y mismas reglas de logs sin PII; timeouts, reintentos y circuit breaker de web/resiliencia.

## Topología y módulos
id: topologia
resumen: Topología de producción y estructura del monolito modular en monorepo, con la regla de dependencias entre paquetes.

Topología: Usuario → Cloudflare (WAF, bots, CDN) → Next.js (Vercel o Fly.io) → API monolítica modular (Fly.io) → PostgreSQL 18.7 · Redis 8.x · S3 · workers/colas → proveedores externos (y motor Python interno si aplica).
Monorepo pnpm workspaces + Turborepo + Changesets + Conventional Commits:
`apps/web` (Next.js), `apps/mobile` (Expo), `apps/api` (monolito), `packages/contracts` (Zod, tipos, errores), `packages/ui` (design system accesible), `packages/config` (tsconfig, Biome, Tailwind), `packages/telemetry` (OpenTelemetry, logger, redacción de PII), `packages/auth` (sesiones, RBAC/ABAC/ReBAC, passkeys, OAuth), `packages/billing` (pagos, suscripciones, webhooks), `packages/notifications`, `packages/db` (esquema Drizzle, migraciones, repositorios), `packages/integrations` (Stripe, proveedores, motor Python).
Regla: un paquete de dominio solo importa de otro a través de `contracts`, `db` o una interfaz explícita. CI la comprueba (dependency-cruiser o reglas de Biome); un ciclo rompe el build.
Fase `validacion`: solo `apps/web` (Astro). Fase `mvp`: `apps/web` + `apps/api` + `contracts`, `db`, `auth`, `config`, `telemetry`; el resto cuando haga falta.

## API: contratos y errores
id: api
resumen: tRPC interno, REST OpenAPI 3.1 versionado para externos, DTOs, errores canónicos y lo que nunca se expone.

Interno: tRPC solo entre aplicaciones propias. Cada procedimiento declara input y output Zod, aplica `authorize()` antes de tocar datos, registra auditoría cuando corresponde y devuelve DTOs, nunca entidades ORM.
Externo: REST en `/api/v1` con OpenAPI 3.1 generado desde Zod; publica esquema, errores, paginación (cursor), idempotencia y límites. tRPC nunca público.
Error canónico: `{"error": {"code", "message", "request_id", "details": [{"path", "code"}]}}` con códigos VALIDATION_ERROR, UNAUTHENTICATED, FORBIDDEN, NOT_FOUND, CONFLICT, RATE_LIMITED, IDEMPOTENCY_CONFLICT, UPSTREAM_UNAVAILABLE, INTERNAL_ERROR.
Nunca se exponen: stack traces, SQL, rutas internas, IDs de proveedor, versiones de dependencias, variables de entorno, secretos, tokens ni PII.

## PostgreSQL y modelado
id: datos
resumen: Reglas de modelado, índices medidos, migraciones expand/contract y pgvector.

1. PostgreSQL es la fuente de verdad. 2. `uuidv7()` (nativo en PostgreSQL 18) para IDs públicos y eventos; `bigint generated always as identity` para claves internas de alto volumen. 3. `timestamptz`, nunca `timestamp`. 4. `numeric(14,2)` para dinero (o entero en céntimos), nunca `float`/`double precision`. 5. `jsonb` solo para datos extensibles, nunca para relaciones consultables. 6. Constraints en la base: FK, CHECK, UNIQUE, NOT NULL; la validación de aplicación no basta. 7. Soft delete solo por requisito legal, auditoría o recuperación. 8. Particionado por rango temporal para eventos, auditoría y métricas de gran volumen.
Índices: ninguno sin consulta medida; `CREATE INDEX CONCURRENTLY` en producción; compuestos según filtrado y cardinalidad (p. ej. `(tenant_id, created_at DESC)`); `EXPLAIN (ANALYZE, BUFFERS)` antes y después en el PR.
Migraciones expand/contract: añadir → doble escritura/backfill → leer de lo nuevo → quitar lo viejo en una release posterior. Nunca se elimina una columna en la release que deja de usarla. Migración destructiva: plan de rollback y copia verificada en el PR.
pgvector: `vector(N)` con dimensión explícita, índice HNSW con `vector_cosine_ops` para embeddings normalizados, `halfvec` si el almacenamiento importa. RAG nunca es fuente de verdad: citas, versión del documento y permisos por fila (RLS).

## Multi-tenancy y RLS
id: multitenancy
resumen: Esquema compartido con tenant_id y Row Level Security forzada, contexto de tenant por transacción y PgBouncer.

Toda tabla multi-tenant tiene `tenant_id uuid NOT NULL`, `ENABLE` y `FORCE ROW LEVEL SECURITY` y política `USING (tenant_id = current_setting('app.current_tenant_id')::uuid)` con `WITH CHECK` igual.
El rol de la aplicación no es dueño de las tablas ni tiene `BYPASSRLS`. El tenant sale de la sesión autenticada, nunca del cliente, y se fija con `SET LOCAL app.current_tenant_id` dentro de cada transacción (compatible con PgBouncer en modo transaction). Sin prepared statements con nombre.
Test obligatorio (Testcontainers): un usuario del tenant A no lee, actualiza ni borra filas del tenant B, aunque fuerce el `tenant_id`.

## Búsqueda e IA
id: busqueda-ia
resumen: Full-text search y pg_trgm primero; motores externos solo con necesidad demostrada; reglas de datos para IA.

Búsqueda: PostgreSQL full-text + pg_trgm. Meilisearch solo si la búsqueda es funcionalidad de producto, con ADR. Elasticsearch/OpenSearch solo con necesidad operativa demostrada.
IA: no se envía PII a proveedores sin base legal, contrato y minimización; prompts de usuario no se guardan como texto libre (retención y borrado por usuario y tenant); presupuesto de coste por tenant y usuario en endpoints de IA; las respuestas del modelo se validan con Zod antes de usarse y nunca se ejecutan como código ni SQL.

## Idempotencia y resiliencia
id: resiliencia
resumen: Idempotency-Key en mutaciones críticas, webhooks idempotentes, reintentos acotados, circuit breaker y degradación.

Mutaciones críticas (pagos, uploads, suscripciones, webhooks) aceptan `Idempotency-Key`. Tabla `idempotency_keys(key, tenant_id, endpoint, request_hash, status, response, created_at, expires_at)` con clave primaria `(tenant_id, key)`. Mismo hash → misma respuesta; otro hash → 409 IDEMPOTENCY_CONFLICT; expiración 24-72 h; se guarda el hash del request, no el cuerpo si lleva PII. Webhooks idempotentes por `event_id` del proveedor.
Reintentos solo ante 408, 425, 429, 500, 502, 503, 504, timeout o error de red; nunca ante 400, 401, 403, 404, 409 ni 422. Backoff `base·2^n + random(0, base)`, máximo 3, con deadline global por request. Circuit breaker y bulkhead por dependencia externa. Degradación: caché de lectura, cola diferida, feature flag o modo reducido.

## OWASP A01:2025 Broken Access Control
id: owasp-a01
resumen: Autorización en servidor por objeto, deny by default, nada de identidad desde el cliente y registro de denegaciones.

Autorización en el servidor en cada endpoint, procedimiento y recurso, por objeto y no solo por rol: `if (!(await can(ctx.user, "invoice:read", invoice))) throw new ForbiddenError()`. RBAC para roles estables; ABAC/ReBAC para permisos por recurso u organización. Deny by default. Nunca se acepta `userId`, `orgId`, `tenantId` ni `role` del cliente. Denegaciones registradas con actor, recurso, acción, decisión y motivo. IDs no secuenciales en URLs públicas. Rate limit por usuario, IP, tenant y endpoint sensible. Test por endpoint: sin sesión → 401; otro tenant → 403/404; rol insuficiente → 403.

## OWASP A02:2025 Security Misconfiguration
id: owasp-a02
resumen: Producción sin debug ni diagnósticos expuestos, configuración validada al arrancar, contenedores mínimos, CORS y cookies estrictas.

Producción sin debug, stack traces, source maps públicos ni endpoints de diagnóstico (`/debug`, `/metrics`, `/actuator`, `/health` con detalles). Configuración validada al arrancar con Zod y fail-fast si falta una variable. Docker multi-stage, usuario no root, filesystem de solo lectura, capabilities mínimas. Sin listado de directorios ni métodos HTTP innecesarios. CORS con lista explícita de orígenes. Cookies `HttpOnly; Secure; SameSite=Lax` (Strict en sesión de administración), `Path=/`, `Domain` mínimo y prefijo `__Host-`. HSTS con preload solo tras confirmar HTTPS estable en todos los subdominios. Cabeceras: web/cabeceras.

## OWASP A03:2025 Software Supply Chain Failures
id: owasp-a03
resumen: Versiones exactas, lockfile congelado, SCA, SBOM, scripts de instalación bloqueados y revisión humana de dependencias.

Versiones exactas en package.json y `pnpm-lock.yaml` obligatorio (`pnpm install --frozen-lockfile` en CI). SCA con `osv-scanner` y `pnpm audit` en cada PR. SBOM CycloneDX en cada build. Renovate. Revisión humana para dependencias nuevas, actualizaciones mayores y cambios de permisos. pnpm con `onlyBuiltDependencies` (lista explícita de paquetes que pueden ejecutar scripts de instalación) y `minimumReleaseAge` de 7 días. Acciones de GitHub fijadas por SHA. Tokens de CI con permisos mínimos (`permissions:` explícito por workflow). Secretos de build separados de los de runtime. Imágenes firmadas con cosign donde el proveedor lo permita.

## OWASP A04:2025 Cryptographic Failures
id: owasp-a04
resumen: TLS 1.3, cifrado en reposo con KMS, Argon2id para contraseñas, algoritmos prohibidos y aleatoriedad criptográfica.

TLS 1.3 (1.2 solo como compatibilidad). HTTPS obligatorio. Datos sensibles cifrados en reposo con AES-256-GCM gestionado por KMS, con versión de clave para rotar. Contraseñas con Argon2id (bcrypt solo si no hay Argon2id); se hashean, nunca se cifran. Prohibidos MD5, SHA-1, DES, 3DES y modo ECB. Claves en KMS o gestor de secretos. Nunca se registran tokens, refresh tokens, códigos de autorización ni PII sensible. Tokens y nonces con `crypto.randomBytes`/`crypto.getRandomValues`; un UUID nunca es un secreto.

## OWASP A05:2025 Injection
id: owasp-a05
resumen: SQL parametrizado, validación Zod de toda entrada, prohibición de eval y HTML peligroso, escape contextual y protección SSRF.

Consultas parametrizadas siempre (Drizzle o `sql` con parámetros); prohibido concatenar SQL. Toda entrada externa validada con Zod: tipo, longitud, formato, rango, enum y codificación. Prohibidos `eval`, `new Function`, `child_process.exec` con datos del usuario y `dangerouslySetInnerHTML` (si hace falta HTML, DOMPurify y una regla de lint con excepción documentada). Texto plano por defecto; escape contextual (HTML, atributo, URL, JS, CSS). URLs validadas: esquema y dominio permitidos, sin credenciales. SSRF: bloqueo de IPs privadas, loopback, link-local y endpoints de metadatos, resolviendo el DNS y comprobando la IP final (anti DNS rebinding). Nunca se pasa input del usuario a shell, intérpretes, plantillas, regex dinámicas ni deserializadores.

## OWASP A06:2025 Insecure Design
id: owasp-a06
resumen: Modelo de amenazas por funcionalidad sensible, casos de abuso, minimización, cuotas por tenant y nada decidido en el cliente.

Modelo de amenazas (STRIDE breve en `docs/security/`) para auth, billing, archivos, integraciones, permisos, IA y webhooks, con casos de abuso además de historias de usuario. Minimización de datos y retención y borrado por tipo de dato. Feature flags para apagar una funcionalidad comprometida. Cuotas por tenant: rate limits, almacenamiento, llamadas API y coste. El cliente nunca autoriza, calcula precios, valida límites ni decide permisos. Anti-enumeración en login, registro y recuperación: respuestas genéricas y tiempo constante cuando sea posible.

## OWASP A07:2025 Authentication Failures
id: owasp-a07
resumen: Passkeys primero, OAuth 2.1/OIDC con librería, PKCE, validación completa de tokens, sesiones seguras, refresh tokens rotatorios y MFA.

Passkeys/WebAuthn como método preferente; OAuth 2.1 + OIDC para login federado con librería mantenida (Auth.js o Better Auth; nunca OAuth hecho a mano). PKCE obligatorio en clientes públicos; `state` y `nonce` aleatorios. Validar `iss`, `aud`, `exp`, `iat`, `nbf`, firma y algoritmos de una lista; rechazar `alg: none`. Sesiones en cookie `HttpOnly; Secure; SameSite`. Refresh tokens rotatorios, de un uso y revocables, con detección de reutilización que revoca toda la familia. MFA obligatorio para administradores, cambio de email, dispositivo nuevo y operaciones financieras. Rate limit por IP, cuenta y dispositivo, con bloqueo progresivo (no permanente). Eventos registrados: login, logout, MFA, recuperación, cambio de email, revocación y acceso sospechoso.

## OWASP A08:2025 Software or Data Integrity Failures
id: owasp-a08
resumen: Firma y verificación de webhooks y artefactos, integridad del pipeline, SRI y nada de deserializar datos no confiables.

Webhooks verificados por firma (HMAC del proveedor, comparación en tiempo constante) y ventana de timestamp de 5 minutos contra replays. Artefactos de build reproducibles y con provenance; despliegue solo desde CI tras merge en una rama protegida. Ramas protegidas: sin push directo a main, sin force push, checks obligatorios y revisión humana en rutas sensibles. Scripts de terceros en el navegador solo con Subresource Integrity (`integrity` + `crossorigin`) o self-hosted. No deserializar datos no confiables a objetos (solo JSON + Zod). Actualizaciones OTA móviles firmadas. Las migraciones y el código que llega a producción pasan por el mismo pipeline: nada se aplica a mano sin registro.

## OWASP A09:2025 Security Logging and Alerting Failures
id: owasp-a09
resumen: Registro de auditoría de eventos de seguridad, alertas accionables, retención y protección de los logs sin PII.

Auditoría append-only (tabla particionada por mes o servicio externo) de: logins y fallos, MFA, cambios de permisos y roles, accesos denegados, cambios de email y contraseña, exportaciones de datos, operaciones de facturación y cambios de configuración. Campos: `occurred_at`, `actor` (pseudónimo), `tenant_id`, `action`, `resource`, `decision`, `request_id`, `ip_hash`. Alertas (con dueño y runbook en `docs/runbooks/`): picos de 401/403, fallos de login por cuenta e IP, reutilización de refresh token, firmas de webhook inválidas, errores 5xx por encima del presupuesto y cambios de rol de administrador. Retención: 1 año para auditoría de seguridad y 30 días para logs de aplicación, salvo requisito legal. Los logs no llevan PII, tokens, cookies ni cuerpos de request.

## OWASP A10:2025 Mishandling of Exceptional Conditions
id: owasp-a10
resumen: Fallar cerrado, manejo centralizado de errores, transacciones sin estados a medias, timeouts y límites de recursos.

Fallar cerrado: si la autorización, la validación, el rate limit o un proveedor de identidad fallan o no responden, se deniega. Manejo de errores centralizado (un solo error handler en Fastify y `error.tsx`/`global-error.tsx` en Next.js) que responde con el error canónico (web/api) y registra con `request_id`. Prohibido tragar excepciones (`catch {}`) sin registrar ni devolver un error tipado; Biome lo marca. Operaciones de varios pasos en una transacción o con compensación explícita (outbox para eventos); nunca estados a medias. Timeouts en toda llamada de red y consulta (`statement_timeout`), límites de tamaño de body, de archivo, de paginación y de recursos por request. Errores de proveedor externo → UPSTREAM_UNAVAILABLE con degradación (web/resiliencia), nunca 500 con detalles.

## Cabeceras HTTP y CSP
id: cabeceras
resumen: Cabeceras de seguridad exactas, CSP con nonce por respuesta y cómo verificarlas.

`Strict-Transport-Security: max-age=31536000; includeSubDomains; preload` (preload solo tras confirmar HTTPS en todos los subdominios) · `X-Content-Type-Options: nosniff` · `Referrer-Policy: strict-origin-when-cross-origin` · `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()` (abrir solo lo que el producto use) · `Cross-Origin-Opener-Policy: same-origin` · `Cross-Origin-Resource-Policy: same-origin` · `Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{random}' 'strict-dynamic'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'; upgrade-insecure-requests; report-to csp`.
CSP: nonce por respuesta generado en el middleware de Next.js; sin `unsafe-inline` ni `unsafe-eval` en scripts; `connect-src`, `img-src`, `font-src` y `frame-src` restringidos a lo que se usa; violaciones reportadas a un endpoint propio. Las páginas estáticas de Astro usan hashes en lugar de nonces.
Verificación: test E2E que comprueba las cabeceras en la respuesta de la preview y rechaza el despliegue si falta alguna.

## Rate limiting y anti-abuso
id: rate-limit
resumen: Límites distribuidos en Redis por caso de uso, cabeceras de respuesta y uso justificado de Turnstile.

Límites (ventana deslizante en Redis): login 5 / 15 min por IP + email · recuperación de contraseña 3 / hora por email · registro 5 / hora por IP · API 100 / minuto por usuario · webhooks 1000 / minuto por tenant · uploads 20 / hora por usuario · endpoints de IA con presupuesto por tenant y usuario. Respuesta `429` con `Retry-After`, `RateLimit-Limit`, `RateLimit-Remaining` y `RateLimit-Reset`. Cloudflare Turnstile en registro, lista de espera y recuperación; no en flujos autenticados normales.

## Secretos
id: secretos
resumen: Dónde viven los secretos, dónde nunca pueden aparecer, rotación y escaneo que bloquea el merge.

Ningún secreto en Git, frontend, logs, trazas, errores, snapshots, fixtures ni PRs. Variables `NEXT_PUBLIC_*` revisadas en cada PR: nunca contienen secretos. Gestor de secretos: Infisical (o el del proveedor: Fly.io secrets, Vercel env cifradas) con entornos separados. Rotación cada 90 días e inmediata ante sospecha. Identidad de workload (OIDC de GitHub Actions hacia el proveedor) en vez de claves estáticas cuando se pueda. Gitleaks en cada PR y en pre-commit; un hallazgo bloquea el merge.

## Validación de demanda
id: demanda
resumen: Hipótesis falsable, métrica primaria, guardarraíles y criterio de éxito antes de construir; landing y lista de espera primero.

Antes de código: problema, usuario, alternativa actual y resultado medible; hipótesis falsable; métrica primaria, métricas de guardarraíl y criterio de éxito, en `docs/decisions/0003-hipotesis.md`. Validación con landing, lista de espera, entrevistas, prototipo navegable o fake-door. No se construye infraestructura compleja sin evidencia de uso repetido. El MVP es un recorrido completo, no muchas funcionalidades a medias. Se mide activación, retención D1/D7/D30, conversión, tiempo hasta valor y churn.
Ejemplo: hipótesis «los instaladores necesitan exportar el presupuesto en BC3» → métrica primaria «% de usuarios que exportan en 7 días» → guardarraíles «API p95 < 500 ms, error < 1 %, churn semanal no sube, 0 quejas de privacidad» → éxito «≥ 25 % exportan en 7 días».

## Telemetría privacy-first
id: telemetria
resumen: Eventos de producto propios, sin PII, con consentimiento granular y documentación RGPD.

Telemetría first-party. Eventos mínimos: page_viewed, signup_started, signup_completed, onboarding_started, onboarding_completed, feature_used, task_completed, error_occurred, upgrade_started, upgrade_completed, churn_risk_detected.
Nunca a analítica: email, teléfono, dirección, tokens, contenido de documentos ni prompts. IDs pseudónimos rotatorios. Consentimiento granular antes de session replay, mapas de calor o analítica de terceros; enmascarado de inputs, iframes, canvas, pagos, contraseñas y datos financieros. Borrado por usuario y por tenant. Registro de actividades de tratamiento (base legal, finalidad, retención, encargados y transferencias) en `docs/security/rgpd.md`. Sin cookies de terceros para analítica de producto.

## Rendimiento y SLOs
id: rendimiento
resumen: Objetivos de Core Web Vitals y SLOs ligados a negocio, presupuesto de rendimiento y técnicas obligatorias.

Objetivos (p75 en campo, móvil): LCP < 1,5 s · INP < 100 ms · CLS ≤ 0,05 global y 0 en checkout, auth y pago (layout reservado) · TTFB < 200 ms · API p95 < 300 ms · error < 0,1 % · disponibilidad 99,9 % mensual.
Presupuesto (Lighthouse CI falla el PR si se supera): JS inicial ≤ 150 KB comprimido · CSS crítico ≤ 30 KB · imagen hero ≤ 120 KB en AVIF/WebP · máximo 2 familias de fuentes WOFF2 self-hosted con subset y `font-display: swap`.
Técnicas: code splitting por ruta y componente pesado; Server Components por defecto; prefetch solo de rutas probables; `next/image` con `sizes` y `priority` solo para el LCP; reservar altura y `aspect-ratio`; no hidratar lo estático; `Cache-Control` explícito en CDN; nunca cachear respuestas autenticadas sin `Vary` correcto; `stale-while-revalidate` solo con datos tolerantes. Medición real con web-vitals (RUM propio) además de Lighthouse en laboratorio.

## Accesibilidad
id: accesibilidad
resumen: WCAG 2.2 AA con reglas concretas, axe-core en CI y prueba manual por release.

HTML semántico; contraste 4,5:1 (texto normal) y 3:1 (grande y componentes); foco visible en todos los controles; todo usable con teclado; `aria-label` solo si el texto visible no basta; prohibido `div` con `onClick` como botón; formularios con `label`, `aria-describedby` y errores asociados; nunca solo color para indicar estado; respetar `prefers-reduced-motion`; objetivos táctiles de 24×24 px como mínimo (44×44 recomendado); zoom al 200 % sin pérdida. axe-core en Playwright sobre las rutas críticas (0 violaciones serias o críticas); prueba manual con VoiceOver, TalkBack, teclado y zoom en cada release.

## Testing
id: testing
resumen: Pirámide de tests con herramientas exactas, qué cubre cada nivel, cuándo se ejecuta y reglas obligatorias.

Unit: Vitest (lógica pura, validadores, políticas) en cada commit. Contrato: Zod + OpenAPI en cada PR. Integración: Vitest + Testcontainers con PostgreSQL 18 real (repositorios, RLS, migraciones, transacciones, colas). E2E: Playwright contra la preview con datos sintéticos (login, registro, pago, recuperación, permisos). Visual: Playwright screenshots (producción). Seguridad: Semgrep (SAST), osv-scanner (SCA), Gitleaks, ZAP baseline nightly (producción). Rendimiento: Lighthouse CI en cada PR; k6 nightly (producción). Accesibilidad: axe-core en cada PR.
Reglas: sin red externa salvo tests etiquetados; sin mocks de base de datos para persistencia; cada migración con test de upgrade (y downgrade cuando se pueda); cada endpoint público con tests de autorización, validación, idempotencia y rate limit; cada webhook con firma, replay, duplicado y fallo del proveedor; cada flujo de pago con idempotencia, reembolso, expiración y conciliación; sin secretos, PII ni datos de producción en tests; un PR no baja la cobertura de rutas críticas sin justificación.

## Observabilidad
id: observabilidad
resumen: OpenTelemetry en todas las capas con atributos de Semantic Conventions, trazas W3C, logs JSON sin PII y SLOs por ruta.

OpenTelemetry en servidor y cliente HTTP, base de datos, colas, caché, APIs externas, jobs, web y móvil, exportando por OTLP a Grafana Cloud (Loki, Tempo, Mimir; capa gratuita en MVP).
Atributos (Semantic Conventions): `service.name`, `service.version`, `deployment.environment.name`, `http.request.method`, `http.route`, `http.response.status_code`, `db.system.name`, `db.operation.name`, `error.type`, más `tenant.id`, `user.id` pseudónimo y `request.id`. W3C Trace Context (`traceparent`, `tracestate`). Muestreo de cabecera más muestreo de cola para errores y latencias altas. Logs JSON correlados por `request_id`, `tenant_id` y `trace_id`, con redacción de campos sensibles antes de exportar.
SLOs por ruta crítica: API crítica 99,9 % / 30 días, p95 < 300 ms, error < 0,1 %; auth 99,95 %, login p95 < 500 ms; pagos 99,95 %, webhook p95 < 1 s, error < 0,05 %. Error budget 99,9 % = 43,2 min/mes; si se agota: congelar features no críticas, priorizar fiabilidad, postmortem sin culpa, acción preventiva y revisión de alertas ruidosas.

## CI/CD
id: cicd
resumen: Los checks de cada PR por fase, reglas de merge y despliegue, migraciones y rollback.

Checks por PR (fase mínima entre paréntesis): install con lockfile congelado (v) · typecheck (v) · Biome lint y formato (v) · Vitest (v) · Gitleaks (v) · osv-scanner (v) · Lighthouse CI (v) · Playwright crítico + axe (mvp; smoke en landing) · Testcontainers (mvp con datos) · SBOM CycloneDX (mvp) · build reproducible (v) · preview (mvp) · validación OpenAPI (producción) · migration dry-run (mvp con datos) · Semgrep (mvp).
Reglas: no se fusiona con checks rojos; nunca `--force` ni saltarse la protección de rama; revisión humana para auth, billing, infraestructura, permisos, migraciones y seguridad (CODEOWNERS); preview automática por rama; producción solo tras merge con checks verdes; feature flags para separar deploy de release; rollback instantáneo de la aplicación (redeploy de la imagen anterior); migraciones expand/contract; las destructivas con plan de rollback y copia verificada.

## Reglas para agentes de IA
id: agentes
resumen: Las 18 reglas que todo agente sigue en un proyecto web o móvil de Omar, y la definición de hecho.

1. Leer CLAUDE.md, ARCHITECTURE.md, CONTRIBUTING.md y docs/ antes de proponer cambios. 2. No inventar APIs, rutas, tablas, columnas, variables de entorno ni comandos. 3. Si falta información, preguntar. 4. Usar los contratos de `packages/contracts`. 5. Validar toda entrada con Zod. 6. No devolver entidades ORM. 7. No acceder a la base de datos fuera de los repositorios de `packages/db`. 8. Sin dependencias circulares. 9. Sin dependencias nuevas sin justificación (y revisión humana). 10. Sin `any`, `as unknown as`, `@ts-ignore` ni desactivar lint sin justificación fechada. 11. No desactivar reglas de seguridad. 12. Sin secretos, PII ni datos reales en tests. 13. Tests para todo cambio de comportamiento. 14. Typecheck, lint, tests y build antes de decir «hecho». 15. Migraciones expand/contract. 16. No eliminar columnas en la release que deja de usarlas. 17. Documentar cambios de API, permisos, datos y variables de entorno. 18. Auth, billing, infraestructura, seguridad y migraciones: revisión humana.
Definición de hecho: tipado estricto; tests unitarios y de integración; E2E del flujo crítico; migración reversible y compatible; observabilidad; logs sin PII; métricas y alertas; seguridad revisada; accesibilidad verificada; rendimiento medido; documentación al día; CI verde; preview desplegada; plan de rollback; revisión humana si toca seguridad, dinero, infraestructura o datos sensibles.

## ADR
id: adr
resumen: Formato de las decisiones de arquitectura y los ADR que nace con cada proyecto.

Cada decisión importante: `docs/decisions/NNNN-titulo.md` con secciones Estado, Contexto, Decisión, Consecuencias y Alternativas consideradas. ADR iniciales que crea JARVIS: 0001 stack canónico, 0002 versiones comprobadas, 0003 hipótesis y métricas de demanda, 0004 fase de producto, 0005 motor Python como servicio interno (solo si aplica). Desviarse de este pilar exige un ADR que diga qué controles sustituyen a la regla.
