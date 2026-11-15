---
name: Revisión de seguridad antes de desplegar
description: Checklist OWASP Top 10:2025 (A01-A10), cabeceras, CSP, secretos y cadena de suministro sobre el diff de un proyecto web.
version: 0.1.0
status: draft
requires: [git]
---

# Revisión de seguridad antes de desplegar

Reglas completas: `cerebro_leer('web/owasp-a01')`, `cerebro_leer('web/owasp-a02')`, `cerebro_leer('web/owasp-a03')`, `cerebro_leer('web/owasp-a08')`, `cerebro_leer('web/owasp-a10')`, `cerebro_leer('web/cabeceras')`, `cerebro_leer('web/secretos')`.

Recorre el diff con estas preguntas y cita archivo:línea para cada hallazgo:
- A01: ¿cada acceso nuevo autoriza por objeto? ¿algún identificador de usuario, tenant o rol viene del cliente?
- A02: ¿debug, source maps o endpoints de diagnóstico expuestos? ¿cookies y CORS como dice la regla?
- A03: ¿dependencias nuevas, rangos `^`/`~`, lockfile sin actualizar o scripts de instalación nuevos?
- A04/A05: ¿secretos o tokens en logs? ¿SQL concatenado, `dangerouslySetInnerHTML`, `eval`, URLs sin validar (SSRF)?
- A06/A07: ¿lógica de precio o permisos en el cliente? ¿cambios en sesión, OAuth, MFA o tokens?
- A08: ¿webhooks sin verificar la firma? ¿scripts de terceros sin SRI?
- A09: ¿los eventos de seguridad nuevos se registran sin PII?
- A10: ¿`catch` vacíos, operaciones a medias sin transacción, llamadas sin timeout, fallos que dejan pasar?
- Cabeceras y CSP intactas (nonce, sin unsafe-inline). Gitleaks y osv-scanner en verde.
Cualquier cambio en auth, billing, permisos, migraciones o infraestructura: revisión humana obligatoria.
