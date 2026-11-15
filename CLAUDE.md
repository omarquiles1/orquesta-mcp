# orquesta-mcp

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

Forma de trabajar: este repo (`omarquiles1/orquesta-mcp`, rama `main`) es la base de todas las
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

## Ecosistema de 3 repos (desde el 14/11/2026)
Este repo es el **cerebro** de un ecosistema con dos piezas más; los tres comparten el contrato
`protocolo/tarea_v1.schema.json` (copia idéntica del original de JARVIS) y no comparten código.

| Repo | Papel | Cómo se habla con él |
|---|---|---|
| `omarquiles1/jarvis` | Orquestador: despacha tareas, registra resultados (`ecosistema/registro/`) y decide | `python ecosistema.py …` en su carpeta (hermana de esta: `../JARVIS`) |
| **`omarquiles1/orquesta-mcp`** (este) | Cerebro: herramientas MCP (modelos, documentos, imágenes, `cerebro_*`) | Protocolo MCP por stdio: `uv run megacerebro-mcp`. JARVIS es un cliente MCP más, como Claude Code |
| `omarquiles1/hardware-ia` | Banco de validación: instala un commit aislado, pasa los tests y mide arranque, latencia, memoria y energía | `04-banco-validacion/validar.py` en `../HARDWARE-IA`, o `validar.yml` en GitHub |

- **Regla: ninguna funcionalidad de orquesta-mcp está cerrada hasta que JARVIS registra el informe
  `aprobada` de hardware-ia para ese commit.** Compruébalo con `python ../JARVIS/ecosistema.py cerrada
  orquesta-mcp <sha>` (en GitHub: el check `ecosistema/hardware-ia` del commit o PR). Si sale
  `rechazada`, los motivos (tests, umbrales de `hardware-ia/04-banco-validacion/umbrales.json`) dicen qué arreglar.
- Validar en local antes de dar algo por hecho: `python ../JARVIS/ecosistema.py validar orquesta-mcp` (valida
  el último commit, no los cambios sin confirmar).
- En GitHub es automático: `ci.yml` pasa los tests y, si van bien, envía la tarea a hardware-ia
  (`repository_dispatch` con el secret `ECOSISTEMA_TOKEN`); el resultado vuelve a JARVIS, que comenta el PR.
- El banco llama de verdad a `list_providers`, `cerebro_indice` y `cerebro_buscar` (no gastan créditos)
  y exige 12 herramientas, arranque < 15 s, latencia < 2 s y memoria < 400 MB. Si añades o renombras
  herramientas, actualiza `umbrales.json` de hardware-ia en el mismo cambio.
- Si cambias el contrato, cámbialo primero en JARVIS y copia el archivo aquí y en hardware-ia
  (`python ../JARVIS/ecosistema.py contrato` debe dar OK en los tres).

## Gasto (desde el 15/11/2026, idea de ECC)
Cada llamada de pago (`ask_model`, `analyze_documents`) se apunta en `outputs/gasto.jsonl` (por equipo, fuera de
git) con tokens y coste estimado con `pricing`. `consumo` lo resume sin coste. Con
`defaults.presupuesto_diario_usd` en el yaml, al llegar al tope las herramientas de pago responden `ERROR`
antes de llamar al proveedor (sin línea = sin tope). El gasto de Claude Code no va aquí: lo mide JARVIS
(`autonomo.py consumo`). El pilar `conocimiento/08-ecc.md` resume lo aprovechable de ECC.

## Skills (desde el 15/11/2026, fase 5 de JARVIS)
Registro en `skills/<id>/`: `SKILL.md` (frontmatter YAML: name, description, version, status, requires) +
`skill.json` (contrato: entradas y salidas, pre y postcondiciones, herramientas MCP, repos, lenguajes y tipos de
tarea, riesgo, `trigger` always/on_match, criterios de aceptación, verificación, requisitos de entorno, autor y
historial). `skills.py` es solo biblioteca estándar: JARVIS lo carga como archivo.
- `skills_buscar(consulta, repo, lenguaje, tipo_tarea, riesgo, maximo≤5)` y `skills_leer(id)`, sin coste.
- Nunca devuelve `deprecated`; `draft` solo en modo prueba. `promoted` va primero. Una skill a la que le falta
  un binario en este equipo no se carga y se dice por qué.
- Estados: `draft` → `validated` (una ejecución con éxito y evidencia) → `promoted` (validación repetida o
  revisión de Omar); `deprecated` si falla de forma recurrente. Las métricas las lleva JARVIS; cambiar el
  `status` es un cambio en `skill.json` que revisa Omar (JARVIS nunca fusiona solo `skills/`).
- Las 3 guías de rol (`jarvis-investigar|implementar|revisar`) son skills `promoted`. `conocimiento/07-guias-jarvis.md`
  se queda como fuente del cerebro y como respaldo de JARVIS.

## Webs y apps (desde el 16/11/2026)
`conocimiento/09-web-apps.md` es la especificación maestra de Omar para webs y apps (stack, datos, API, OWASP Top 10:2025
A01-A10, cabeceras, demanda, rendimiento, accesibilidad, testing, observabilidad, CI/CD, reglas de agentes y ADR), por
fases de producto (validacion → mvp → produccion), con versiones comprobadas contra los registros oficiales el
16/11/2026. Se consulta por temas (`cerebro_leer('web/<tema>')`), nunca entera. Las skills `web-*` empiezan en draft.
Las plantillas que la aplican viven en JARVIS (`jarvis nuevo-proyecto --tipo landing|web-app|movil`).

