# Radar semanal de IA y MCP

El workflow [`radar-ia.yml`](../../.github/workflows/radar-ia.yml) revisa cada lunes los
lanzamientos recientes de una lista curada de repositorios públicos relacionados con MCP y los
SDK de proveedores que usa Orquesta. También puede ejecutarse manualmente desde GitHub Actions.

El resultado es un boletín semanal en Markdown, propuesto mediante un pull request para que una
persona revise fuentes, relevancia y preguntas de investigación antes de publicarlo. El proceso
solo lee metadatos públicos de lanzamientos: no copia código ni documentación, no abre issues, no
modifica el servidor y no fusiona cambios. Si una fuente falla, el boletín marca el resultado como
parcial; si fallan todas, la ejecución falla explícitamente.

La selección actual está en `scripts/radar_ia.py`. Cada entrada enlaza al proyecto original y
propone una pregunta que podría convertirse en una prueba o investigación local; esas preguntas
son hipótesis, no hallazgos ni cambios aprobados. Para ampliar la lista, añade una fuente relevante
y una pregunta específica para Orquesta, no una copia de su implementación.
