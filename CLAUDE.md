# megacerebro-mcp

Servidor MCP en Python 3.12 (uv, SDK `mcp` 2.x → `MCPServer`, antes FastMCP) que expone a Claude
Code llamadas a DeepSeek, OpenAI, xAI y Gemini (un único `AsyncOpenAI` con `base_url`), análisis de
documentos con Gemini (`google-genai`) e imágenes con la cola de fal.ai.

Reglas que no se pueden romper:
- **Nada a stdout** (rompe el protocolo stdio). Logging solo a stderr y a `logs/`.
- Ninguna herramienta espera más de `tool_deadline_s` (22 s): lo que tarde más se convierte en
  `job_id` y se consulta con `job_status`.
- Las herramientas nunca lanzan excepciones: devuelven `ERROR [...]` en texto (`server._safe`).
- Los IDs de modelo solo van en `config/providers.yaml`, y se comprueban en la documentación
  oficial antes de cambiarlos.
- Las imágenes se guardan en `outputs/` y se devuelve la ruta (nunca base64).
- Los tests no tocan la red. openai 3.x y google-genai 2.x usan `httpx2`, no `httpx`, así que
  para ellos se usa `httpx2.MockTransport` o un cliente falso. respx solo sirve para fal.

Forma de trabajar: este repo (`omarquiles1/megacerebro-mcp`, rama `main`) es la base de todas las
mejoras. Antes de cambiar nada, haz `git pull`. Después de cada mejora verificada:
1. Actualiza `docs/estado.html`: las secciones afectadas, la cabecera de estado y una fila nueva en
   el historial.
2. Ejecuta `powershell -ExecutionPolicy Bypass -File docs\generar_pdf.ps1`, que regenera
   `docs/ESTADO_ARQUITECTURA.pdf` y su copia en `OneDrive\PROYECTOS\_RESUMENES\pdf\`.
3. Haz commit y push.

Comandos: `uv sync`, `uv run pytest`, `uv run python scripts/smoke.py` (este último gasta créditos).
