---
name: Landing de validación de demanda
description: Landing en Astro con hipótesis, métrica primaria, lista de espera segura y telemetría sin PII, para validar antes de construir.
version: 0.1.0
status: draft
requires: [node, pnpm]
---

# Landing de validación de demanda

Reglas completas: `cerebro_leer('web/demanda')`, `cerebro_leer('web/telemetria')`, `cerebro_leer('web/stack-contenido')`, `cerebro_leer('web/rate-limit')`.

1. Escribe primero la hipótesis, la métrica primaria, los guardarraíles y el criterio de éxito en `docs/decisions/0003-hipotesis.md`.
2. Página estática en Astro: propuesta de valor, para quién, precio o fake-door, y un único CTA.
3. Lista de espera: endpoint mínimo con validación Zod, Cloudflare Turnstile, rate limit y doble opt-in; el email nunca va a analítica.
4. Eventos: page_viewed, signup_started y signup_completed, con ID pseudónimo. Banner de consentimiento solo si hay analítica no esencial.
5. Política de privacidad con base legal, finalidad, retención y encargados (docs/security/rgpd.md).
6. Lighthouse en verde con el presupuesto; cabeceras con CSP por hashes.
