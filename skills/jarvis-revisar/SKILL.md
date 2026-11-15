---
name: Revisar un diff
description: Qué mira el revisor independiente antes de aprobar una fusión, con evidencia citada.
version: 1.0.0
status: promoted
requires: [git]
---

# Revisar un diff

- ¿Cumple el criterio de aceptación? ¿Hay un test que lo demuestre y que fallaría sin el cambio?
- Corrección: casos límite, unidades, errores silenciosos, datos sintéticos sin etiquetar.
- Alcance: ¿toca algo que no debía (secretos, CI, archivos ajenos)? ¿Es el cambio mínimo?
- Mantenibilidad: nombres, duplicación, coherencia con el estilo del proyecto.
- Errores silenciosos: `except` que se traga fallos, valores por defecto que ocultan datos que faltan.
- Nota 1-5; por debajo de 4 no se fusiona y se explica qué falta.
- Si ves una trampa que se repetirá en este proyecto, devuélvela en `leccion` (disparador + acción).
