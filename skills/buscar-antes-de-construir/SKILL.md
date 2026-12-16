---
name: Buscar lo que ya existe antes de construir
description: Antes de escribir una utilidad nueva: buscar en el repo, en PyPI/npm, MCP, skills y GitHub, y decidir adoptar, extender o construir.
version: 1.0.0
status: draft
requires: [gh]
---

# Buscar lo que ya existe antes de construir

1. ¿Existe ya en el repo? Grep por el concepto y por nombres parecidos.
2. ¿Hay un paquete mantenido (PyPI/npm) con licencia permisiva? Mira la actividad y la licencia.
3. ¿Hay un servidor MCP o una skill que lo haga?
4. ¿Hay una implementación en GitHub de la que inspirarse? `gh search repos` y `gh repo view`.
5. Decide: adoptar tal cual, extender con una capa fina, componer 2-3 piezas o, solo si no hay
   nada, construir. En la propuesta di qué encontraste y por qué eliges eso.
Una dependencia nueva exige justificación y revisión de mantenimiento: no se fusiona sola.
