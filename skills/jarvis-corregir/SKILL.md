---
name: Corregir un fallo de verificación
description: Bucle acotado de reparación: clasificar el fallo, hipótesis de causa raíz, parche mínimo y verificar.
version: 1.0.0
status: draft
requires: [git]
---

# Corregir un fallo de verificación

1. Lee la clase de fallo, el comando, los tests que fallan y el log filtrado que te da JARVIS.
2. Formula UNA hipótesis concreta de causa raíz: archivo, línea y motivo. Escríbela en `hipotesis`.
3. Si la causa está fuera de tu alcance (dependencia sin instalar, entorno, permisos, red), no lo
   intentes: `hecho = false` y explícalo en la hipótesis.
4. Aplica el parche mínimo que corrige esa causa. Nunca borres, saltes ni debilites tests.
5. Repite exactamente el comando que fallaba y comprueba que pasa.
6. Si el mismo fallo sigue, no insistas con la misma idea: cambia de hipótesis o ríndete con evidencia.
