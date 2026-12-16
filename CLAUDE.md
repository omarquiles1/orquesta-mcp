# orquesta-mcp

Servidor MCP stdio en Python 3.12. Claude Code u otro cliente MCP es el único orquestador; este
servidor ejecuta herramientas y no toma decisiones de selección o delegación.

## Invariantes

- Nada a stdout: el canal está reservado para MCP. Logging solo a stderr y archivos, con secretos
  enmascarados. Los tests comprueban que `src/` no contenga `print(`.
- El plazo predeterminado de herramienta es 22 s. El trabajo más largo devuelve un `job_id` y se
  consulta con `job_status`; los trabajos persisten en `outputs/jobs.json`.
- Las herramientas devuelven errores accionables sin lanzar excepciones ni exponer trazas.
- Como máximo 3 reintentos, solo para 429, 5xx o errores de red; no reintentar 400, 401, 403 ni 404.
- El servidor arranca aunque falten claves o la configuración YAML sea inválida. Nunca guardar
  claves en `config/providers.yaml`.
- IDs de modelos, precios y límites residen en `config/providers.yaml`; verificar con documentación
  oficial antes de cambiarlos.
- `analyze_documents` solo lee dentro de `documents.allowed_dirs`; la configuración de ejemplo
  permite únicamente `./documents`. No añadir carpetas privadas o sensibles por defecto.
- Las imágenes se guardan bajo `outputs/images/` y se devuelve una ruta, nunca base64.
- Las pruebas no deben hacer llamadas de red ni a proveedores. Usa mocks y ejecuta
  `uv run ruff check` y `uv run pytest -q`. No ejecutes `scripts/smoke_test.py` salvo autorización
  explícita: realiza llamadas reales que pueden tener coste.
- No guardar secretos, rutas de máquinas concretas ni datos personales en archivos del repositorio.
- Mantener cambios dentro de este repositorio. No acceder ni modificar otros repositorios.
- No hacer commit o push sin autorización explícita.

## Configuración y compatibilidad

El nombre visible del proyecto es `orquesta-mcp`. Por compatibilidad se conservan el paquete
`megacerebro_mcp`, el ejecutable `megacerebro-mcp`, el identificador MCP `megacerebro` y el prefijo
de entorno `MEGACEREBRO_`. No renombrarlos sin una estrategia de migración.

El registro en `skills/` es una biblioteca interna expuesta mediante `skills_buscar` y `skills_leer`.
No asumir que Copilot CLI descubre esa ubicación ni que interpreta los campos extra de `skill.json`;
comprobar la documentación de la CLI antes de afirmar compatibilidad.

## Documentación

Actualizar `README.md` y las secciones afectadas de `docs/estado.html` al cambiar comportamiento,
configuración o herramientas. `docs/generar_pdf.ps1` genera una copia local; cualquier copia
externa debe ser opcional y no incluir rutas personales predeterminadas.
