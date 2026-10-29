"""Servidor MCP (stdio). No decide nada: solo ejecuta llamadas a otros modelos."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from functools import lru_cache

from mcp.server.mcpserver import MCPServer

from .documents import DocumentAnalyzer
from .images import FalClient
from .jobs import Job, JobStore
from .log import setup_logging
from .providers import LLMRouter
from .retry import ToolError, format_error
from .settings import ProvidersConfig, Settings, get_settings, load_providers

log = logging.getLogger("megacerebro")

mcp = MCPServer(
    "megacerebro",
    instructions=(
        "Caja de herramientas para consultar otros modelos (DeepSeek, OpenAI, xAI, Gemini) y generar "
        "imágenes con fal.ai. Ninguna herramienta bloquea más de ~25 s: si responde 'PENDIENTE job_id=…', "
        "consulta después con job_status. Los errores llegan como texto que empieza por 'ERROR'."
    ),
)


@dataclass
class App:
    settings: Settings
    cfg: ProvidersConfig
    router: LLMRouter
    docs: DocumentAnalyzer
    fal: FalClient
    jobs: JobStore


@lru_cache
def get_app() -> App:
    settings = get_settings()
    cfg = load_providers(settings.providers_file)
    return App(
        settings=settings,
        cfg=cfg,
        router=LLMRouter(cfg, settings),
        docs=DocumentAnalyzer(cfg, settings),
        fal=FalClient(cfg, settings),
        jobs=JobStore(settings.outputs_dir / ".jobs.json"),
    )


async def _safe(fn: Callable[[], Awaitable[str]]) -> str:
    try:
        return await fn()
    except Exception as e:  # nunca tumbar el proceso
        if isinstance(e, ToolError):
            log.info("ToolError: %s", e)
        else:
            log.exception("Fallo en herramienta")
        return format_error(e)


@mcp.tool()
async def ask_model(provider: str, prompt: str, system: str | None = None, model: str | None = None) -> str:
    """Envía un prompt a otro LLM y devuelve su respuesta en texto.

    provider: deepseek | openai | xai | gemini (ver list_providers).
    model: opcional; si se omite se usa el modelo por defecto del proveedor.
    Si tarda más de ~22 s devuelve 'PENDIENTE job_id=…' (consultar con job_status).
    """
    app = get_app()
    return await _safe(
        lambda: app.jobs.run_with_deadline(
            "ask", app.router.ask(provider, prompt, system, model), app.settings.tool_deadline_s
        )
    )


@mcp.tool()
async def analyze_documents(paths: list[str], question: str) -> str:
    """Analiza archivos locales (PDF, texto, imágenes…) con Gemini y responde a `question`.

    paths: rutas absolutas. Los PDF y los archivos grandes se suben por la Files API de Gemini.
    Si tarda más de ~22 s devuelve 'PENDIENTE job_id=…' (consultar con job_status).
    """
    app = get_app()
    return await _safe(
        lambda: app.jobs.run_with_deadline("docs", app.docs.analyze(paths, question), app.settings.tool_deadline_s)
    )


@mcp.tool()
async def image_submit(prompt: str, model: str | None = None) -> str:
    """Encola una generación de imagen en fal.ai y devuelve un job_id al momento.

    model: endpoint de fal (p. ej. fal-ai/flux/schnell); por defecto el de config/providers.yaml.
    El resultado se obtiene con job_status(job_id), que devuelve la ruta del archivo en ./outputs.
    """
    app = get_app()

    async def run() -> str:
        remote = await asyncio.wait_for(app.fal.submit(prompt, model), app.settings.tool_deadline_s)
        job = app.jobs.add_remote("img", remote)
        return f"job_id={job.id}\nmodelo={remote['model']}\nConsulta el estado con job_status('{job.id}')."

    return await _safe(run)


def _render(job: Job) -> str:
    if job.error:
        return f"FALLIDO job_id={job.id}\n{job.error}"
    if job.paths:
        return f"COMPLETADO job_id={job.id}\n" + "\n".join(f"ruta: {p}" for p in job.paths)
    return f"COMPLETADO job_id={job.id}\n\n{job.result}"


async def _poll_fal(app: App, job: Job) -> str:
    st = await app.fal.status(job.remote)
    status = st.get("status", "?")
    if status in ("IN_QUEUE", "IN_PROGRESS"):
        pos = f", posición en cola {st['queue_position']}" if st.get("queue_position") is not None else ""
        return f"EN_CURSO job_id={job.id} ({status}{pos}, {job.elapsed()})"
    if status != "COMPLETED":
        return f"EN_CURSO job_id={job.id} (estado desconocido de fal: {status})"
    if st.get("error"):
        job.error = f"ERROR [fal {st.get('error_type', '')}] {st['error']}"
    else:
        result = await app.fal.result(job.remote)
        job.paths = [str(p) for p in await app.fal.download_images(result, app.settings.outputs_dir, job.id)]
        job.result = "ok"
    app.jobs.update(job)
    return _render(job)


@mcp.tool()
async def job_status(job_id: str) -> str:
    """Estado de un trabajo largo: EN_CURSO, COMPLETADO (con texto o ruta de archivo) o FALLIDO."""
    app = get_app()

    async def run() -> str:
        job = app.jobs.get(job_id)
        if job is None:
            raise ToolError(f"job_id desconocido: '{job_id}' (los trabajos de texto se pierden al reiniciar).")
        if job.done:
            return _render(job)
        if job.remote is None:
            return f"EN_CURSO job_id={job.id} ({job.kind}, {job.elapsed()})"
        try:
            return await asyncio.wait_for(_poll_fal(app, job), app.settings.tool_deadline_s)
        except TimeoutError:
            return f"EN_CURSO job_id={job.id} (fal no respondió a tiempo; vuelve a consultar)"

    return await _safe(run)


@mcp.tool()
async def list_providers() -> str:
    """Lista proveedores, modelos configurados y si su clave está presente."""
    app = get_app()
    lines = []
    for name, p in app.cfg.providers.items():
        ok = "ok" if app.settings.key(p.api_key_env) else f"SIN {p.api_key_env}"
        lines.append(f"{name} [{ok}] defecto={p.default_model} modelos={', '.join(p.models)}")
    d, i = app.cfg.documents, app.cfg.images
    lines.append(f"analyze_documents [{'ok' if app.settings.key(d.api_key_env) else 'SIN ' + d.api_key_env}] modelo={d.model}")
    lines.append(f"image_submit [{'ok' if app.settings.key(i.api_key_env) else 'SIN ' + i.api_key_env}] defecto={i.default_model} modelos={', '.join(i.models)}")
    return "\n".join(lines)


def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_file, settings.log_level)
    log.info("megacerebro-mcp arrancando (stdio)")
    mcp.run("stdio")
