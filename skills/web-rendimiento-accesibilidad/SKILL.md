---
name: Rendimiento y accesibilidad de una página
description: Mantener Core Web Vitals y presupuesto de rendimiento, y WCAG 2.2 AA, al crear o cambiar una página o componente.
version: 0.1.0
status: draft
requires: [node, pnpm]
---

# Rendimiento y accesibilidad de una página

Reglas completas: `cerebro_leer('web/rendimiento')`, `cerebro_leer('web/accesibilidad')`, `cerebro_leer('web/stack-web')`.

1. Server Component por defecto; `"use client"` solo con interacción real y lo más abajo posible del árbol.
2. Imágenes con `next/image` (AVIF/WebP, `sizes`; `priority` solo en el LCP); reserva altura y `aspect-ratio` (CLS 0 en auth y pago).
3. Nada de JS nuevo en la ruta inicial sin mirar el presupuesto (JS inicial ≤ 150 KB comprimido).
4. HTML semántico: botones con `<button>`, formularios con `label` y errores con `aria-describedby`, foco visible, teclado completo, contraste ≥ 4,5:1.
5. Verifica con Lighthouse CI (presupuesto) y axe-core en Playwright (0 violaciones serias o críticas).
