---
name: Crear o cambiar un endpoint de API
description: Endpoint tRPC o REST /api/v1 con contrato Zod, autorización por objeto, errores canónicos, idempotencia, rate limit y sus tests.
version: 0.1.0
status: draft
requires: [node, pnpm]
---

# Crear o cambiar un endpoint de API

Reglas completas: `cerebro_leer('web/api')`, `cerebro_leer('web/owasp-a01')`, `cerebro_leer('web/owasp-a05')`, `cerebro_leer('web/multitenancy')`, `cerebro_leer('web/resiliencia')`, `cerebro_leer('web/rate-limit')`.

1. Define input y output en `packages/contracts` con Zod; nunca tipos sueltos en la ruta.
2. `authorize()` / `can()` sobre el objeto antes de leer o escribir; tenant de la sesión, nunca del cliente.
3. Acceso a datos solo por el repositorio de `packages/db` (RLS activa); devuelve DTOs, nunca filas de Drizzle.
4. Errores con el formato canónico y sus códigos; nada de stack traces, SQL ni IDs de proveedor.
5. Mutación crítica: `Idempotency-Key`. Endpoint sensible: rate limit en Redis.
6. Tests: sin sesión 401, otro tenant 403/404, validación 400, idempotencia (mismo hash, otro hash 409) y rate limit 429.
