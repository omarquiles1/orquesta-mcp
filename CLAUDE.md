# megacerebro-mcp

Servidor MCP en Python 3.12 (uv, SDK `mcp` 2.x → `MCPServer`, antes FastMCP) que expone a Claude
Code llamadas a DeepSeek, OpenAI, xAI y Gemini (un único `AsyncOpenAI` con `base_url`), análisis de
documentos con Gemini (`google-genai`) e imágenes con la cola de fal.ai.

Arquitectura fija: Claude Code es el único orquestador; el servidor solo ejecuta llamadas y no
decide nada.

Reglas que no se pueden romper:
- **Nada a stdout** (rompe el protocolo stdio). Logging solo a stderr y a `logs/`, con las claves
  enmascaradas (`log.mask_secrets`). Un test busca `print(` en `src/`.
- Ninguna herramienta espera más de `tool_deadline_s` (22 s): lo que tarde más se convierte en
  `job_id` y se consulta con `job_status`.
- Las herramientas nunca lanzan excepciones ni devuelven trazas: responden `ERROR: <qué falló, en qué
  proveedor y qué hacer>` (`retry.explain` y `server._safe`).
- Como máximo 3 reintentos, y solo ante 429, 5xx o errores de red. Nunca ante 400, 401, 403 o 404.
- Si falta una clave, el servidor arranca igual; un yaml inválido tampoco lo tumba.
- Los IDs de modelo, precios y límites solo van en `config/providers.yaml`, y se comprueban en la
  documentación oficial antes de cambiarlos. En el yaml nunca van claves.
- Las imágenes van a `outputs/images/AAAAMMDD-HHMMSS_slug.png` y se devuelve la ruta (nunca
  base64). Los trabajos se guardan en `outputs/jobs.json` con escritura atómica.
- `analyze_documents` solo lee dentro de `documents.allowed_dirs`, que nunca debe incluir la
  carpeta de la Beca IUTA.
- Los tests no tocan la red. openai 3.x y google-genai 2.x usan `httpx2`, no `httpx`, así que
  para ellos se usa `httpx2.MockTransport` o un cliente falso. respx solo sirve para fal.

Forma de trabajar: este repo (`omarquiles1/megacerebro-mcp`, rama `main`) es la base de todas las
mejoras. Antes de cambiar nada, haz `git pull`. Después de cada mejora verificada:
1. Actualiza `docs/estado.html`: las secciones afectadas, la cabecera de estado y una fila nueva en
   el historial.
2. Ejecuta `powershell -ExecutionPolicy Bypass -File docs\generar_pdf.ps1`, que regenera
   `docs/ESTADO_ARQUITECTURA.pdf` y su copia en `OneDrive\PROYECTOS\_RESUMENES\pdf\`.
3. Haz commit y push.

Comandos: `uv sync`, `uv run pytest`, `uv run ruff check` (ambos deben pasar limpios) y
`uv run python scripts/smoke_test.py` (este último gasta créditos). uv está en
`%APPDATA%\Python\Python312\Scripts\uv.exe` y no en el PATH. En los heredocs de bash, `\\` se
convierte en `\`: para textos con barras invertidas usa la herramienta Write.
