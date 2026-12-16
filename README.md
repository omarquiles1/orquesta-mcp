# orquesta-mcp

Servidor MCP (stdio) que da a Claude Code acceso a otros modelos. **Claude es el único
orquestador**: el servidor no decide nada, solo ejecuta llamadas a DeepSeek, OpenAI, xAI y
Gemini, analiza documentos con Gemini y genera imágenes con fal.ai.

## Instalación

```powershell
cd C:\Users\quile\Dev\herramientas\MEGACEREBRO-MCP
uv sync
copy .env.example .env
```

Rellena en `.env` solo las claves que vayas a usar: `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`,
`XAI_API_KEY`, `GEMINI_API_KEY` y `FAL_KEY`. El servidor arranca aunque falte alguna. La
herramienta que la necesite responderá `Falta X en .env`.

Los modelos, timeouts, `max_tokens`, carpetas permitidas y el presupuesto de imágenes se
configuran en `config/providers.yaml`, donde nunca van claves.

## Registro en Claude Code

uv no está en el PATH de este equipo, así que se usa su ruta absoluta. El comando funciona
desde cualquier carpeta:

```powershell
claude mcp add megacerebro --scope user -- "C:\Users\quile\AppData\Roaming\Python\Python312\Scripts\uv.exe" run --directory "C:\Users\quile\Dev\herramientas\MEGACEREBRO-MCP" megacerebro-mcp
```

Para comprobarlo, ejecuta `claude mcp list` o escribe `/mcp` dentro de una sesión. Después de
cambiar `.env`, reinicia el servidor desde `/mcp`.

## Herramientas

| Herramienta | Ejemplo | Devuelve |
|---|---|---|
| `ask_model` | `ask_model("deepseek", "Revisa este algoritmo: …", system="Sé crítico")` | Texto + modelo, tokens y latencia |
| `analyze_documents` | `analyze_documents(["C:\\Users\\quile\\Dev\\…\\informe.pdf"], "¿Qué conclusiones da?")` | Texto + metadatos |
| `image_submit` | `image_submit("isometric wind turbine, blueprint style")` | `job_id=img-…` al instante |
| `job_status` | `job_status("img-3f9c…")` | `EN_CURSO`, `COMPLETADO` con `ruta: …\outputs\images\20261030-101500_isometric-wind-turbine.png`, o `FALLIDO` |
| `list_jobs` | `list_jobs(5)` | Los últimos trabajos, con estado y ruta |
| `list_providers` | `list_providers()` | Modelos, claves que faltan y límites. No gasta créditos |

## Radar semanal de IA y MCP

El [radar de novedades](docs/radar-ia/README.md) revisa lanzamientos públicos seleccionados de
MCP y de los SDK de proveedores cada lunes. Cada boletín se propone en un pull request para
revisión humana e incluye enlaces y preguntas de investigación relacionadas con Orquesta; no
copia código ni cambia el servidor automáticamente.

Ninguna herramienta bloquea más de ~22 s. Lo que tarde más devuelve `PENDIENTE job_id=…` y
se consulta con `job_status`. Los trabajos se guardan en `outputs/jobs.json` y sobreviven a
un reinicio del servidor.

En `xai`, `ask_model` responde como un modelo normal y **no busca en X**: eso necesitaría la
Responses API con `x_search`.

## Tests

```powershell
uv run pytest            # con mocks: sin red y sin gastar créditos
uv run ruff check
uv run python scripts/smoke_test.py   # claves reales: tabla OK/FALLO, latencia y coste (~0,01 $)
```

## Solución de problemas

| Síntoma | Causa y solución |
|---|---|
| `Falta X_API_KEY en .env` | Añade la clave a `.env` y reinicia el servidor desde `/mcp` |
| `401 en <proveedor>` | La clave es incorrecta o está revocada. Revisa esa variable en `.env` |
| `404 en <proveedor>: no existe '<modelo>'` | El ID del modelo ha cambiado. Corrígelo en `config/providers.yaml` |
| `429 …` | Límite de velocidad o falta de saldo. Ya se reintentó 3 veces con backoff |
| `Timeout en <proveedor>` | Prompt muy largo o proveedor lento. Sube `timeout_s` (global o del proveedor) en el yaml |
| `PENDIENTE job_id=…` | No es un error: la tarea sigue en segundo plano. Consulta con `job_status` |
| `Ruta fuera de las carpetas permitidas` | Añade la carpeta a `documents.allowed_dirs` y usa rutas absolutas |
| `/mcp` muestra el servidor caído | Arráncalo a mano con el comando de registro y mira `logs/megacerebro.log` |
| Windows: `uv` no se reconoce | Usa la ruta completa `%APPDATA%\Python\Python312\Scripts\uv.exe` |
| Windows: rutas en JSON | Escribe `\\` o usa `/`: `C:/Users/quile/...` también vale |

Nunca escribas en stdout dentro de `src/`, porque rompería el protocolo stdio. El log va a
stderr y a `logs/megacerebro.log`, que rota y tiene las claves enmascaradas.
