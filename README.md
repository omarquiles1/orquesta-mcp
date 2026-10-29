# megacerebro-mcp

Servidor MCP (stdio) que da a Claude Code acceso a otros modelos. Claude orquesta; el servidor
solo ejecuta llamadas.

| Herramienta | Qué hace |
|---|---|
| `ask_model(provider, prompt, system?, model?)` | LLM vía API compatible con OpenAI: `deepseek`, `openai`, `xai`, `gemini` |
| `analyze_documents(paths, question)` | Gemini (google-genai); PDFs y archivos grandes por la Files API |
| `image_submit(prompt, model?)` → `job_id` | Encola en fal.ai |
| `job_status(job_id)` | `EN_CURSO` / `COMPLETADO` (texto o `ruta:` en `outputs/`) / `FALLIDO` |
| `list_providers()` | Modelos configurados y qué claves faltan |

Ninguna herramienta bloquea más de ~22 s. Si una llamada de texto se alarga, devuelve
`PENDIENTE job_id=…` y sigue en segundo plano. Hay reintentos con backoff ante 429, 5xx y errores
de red, y los errores llegan como texto `ERROR [...]`. El log va a stderr y a `logs/megacerebro.log`.

## Instalación

```powershell
cd C:\Users\quile\Dev\herramientas\MEGACEREBRO-MCP
uv sync
copy .env.example .env   # y rellena las claves
```

`uv` está en `%APPDATA%\Python\Python312\Scripts\uv.exe` (instalado con pip; no está en el PATH).

## Registro en Claude Code

```powershell
claude mcp add megacerebro --scope user -- "C:\Users\quile\AppData\Roaming\Python\Python312\Scripts\uv.exe" --directory "C:\Users\quile\Dev\herramientas\MEGACEREBRO-MCP" run --frozen megacerebro-mcp
```

Compruébalo con `claude mcp list` o con `/mcp` dentro de una sesión.

## Modelos

Están en `config/providers.yaml` (comprobados en la documentación oficial el 2026-10-30). Para
cambiar el modelo por defecto o añadir un proveedor compatible con OpenAI, basta con editar ese
archivo; no hace falta tocar código.

## Tests

```powershell
uv run pytest                              # con mocks: sin red y sin gastar créditos
uv run python scripts/smoke.py             # claves reales: un "pong" por proveedor y una imagen
uv run python scripts/smoke.py docs C:\ruta\doc.pdf
```

Nota: openai 3.x usa `httpx2`, así que respx no lo intercepta. Los tests inyectan un
`httpx2.MockTransport` en `LLMRouter(http_client=...)`.
