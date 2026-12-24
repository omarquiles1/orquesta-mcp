"""Servidor MCP (stdio). No decide nada: solo ejecuta llamadas a otros modelos.

El SDK mcp 2.x renombró FastMCP a MCPServer; la API de decoradores es la misma.
"""

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from .cerebro import Cerebro, CerebroError
from .documents import MB, DocumentAnalyzer, check_path, guess_mime, tokens_maximos
from .gasto import Gasto
from .images import AmbiguousSubmitError, FalClient
from .jobs import MAX_FALLOS, JobRecord, JobStore
from .log import register_secrets, setup_logging
from .providers import LLMRouter
from .retry import ToolError, format_error
from .settings import ConfigError, ProvidersConfig, Settings, get_settings, load_providers
from .skills import MAXIMO as SKILLS_MAX
from .skills import Registro, SkillError

log = logging.getLogger("orquesta-mcp")

mcp = MCPServer(
    "megacerebro",
    instructions=(
        "Caja de herramientas para consultar otros modelos (DeepSeek, OpenAI, xAI, Gemini), analizar "
        "documentos locales con Gemini, generar imágenes con fal.ai y consultar el cerebro (base de "
        "conocimiento local: cerebro_indice, cerebro_leer, cerebro_buscar). Tú decides qué usar; el servidor solo "
        "ejecuta. consumo muestra el gasto estimado registrado (sin coste). skills_buscar/skills_leer: "
        "registro de skills (como mucho 5 por tarea, sin borradores ni obsoletas). "
        "Ninguna herramienta bloquea más de ~25 s: si la respuesta es 'PENDIENTE job_id=…', consulta "
        "después con job_status. Los errores llegan como texto que empieza por 'ERROR' e indican qué hacer."
    ),
)


# Pistas MCP para el cliente: las de pago salen a internet (open_world) y conviene confirmarlas;
# las locales solo leen. Ninguna borra nada.
PAGO = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=False, open_world_hint=True)
CONSULTA_REMOTA = ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True,
                                  open_world_hint=True)
LOCAL = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
TITULOS = {
    "ask_model": ("Preguntar a otro modelo (de pago)", PAGO),
    "analyze_documents": ("Analizar documentos con Gemini (de pago)", PAGO),
    "image_submit": ("Generar imagen con fal.ai (de pago)", PAGO),
    "job_status": ("Estado de un trabajo", CONSULTA_REMOTA),
    "list_jobs": ("Trabajos recientes", LOCAL),
    "list_providers": ("Proveedores y configuración", LOCAL),
    "consumo": ("Gasto estimado", LOCAL),
    "skills_buscar": ("Buscar skills", LOCAL),
    "skills_leer": ("Leer skill", LOCAL),
    "cerebro_indice": ("Índice del conocimiento", LOCAL),
    "cerebro_leer": ("Leer conocimiento", LOCAL),
    "cerebro_buscar": ("Buscar en el conocimiento", LOCAL),
    "contrastar": ("Contrastar con varias IAs (de pago)", PAGO),
    "list_documentos": ("Ver mis documentos", LOCAL),
}
# Perfil básico (MEGACEREBRO_HERRAMIENTAS=basico): lo de uso diario, para no llenar el contexto.
BASICO = {"ask_model", "contrastar", "analyze_documents", "list_documentos", "job_status", "list_providers", "consumo"}
MAX_CONTRASTE = 3


def _tool():
    """Registra la herramienta con su título y sus pistas según TITULOS."""
    def deco(fn):
        title, ann = TITULOS[fn.__name__]
        return mcp.tool(title=title, annotations=ann)(fn)
    return deco


@dataclass
class App:
    settings: Settings
    cfg: ProvidersConfig
    router: LLMRouter
    docs: DocumentAnalyzer
    fal: FalClient
    jobs: JobStore
    gasto: Gasto | None = field(default=None)

    def __post_init__(self) -> None:
        if self.gasto is None:
            self.gasto = Gasto(self.settings.outputs_dir / "gasto.jsonl")


@lru_cache
def _build_app() -> App:
    settings = get_settings()
    cfg = load_providers(settings.providers_file)
    register_secrets(settings.secrets())
    return App(
        settings=settings,
        cfg=cfg,
        router=LLMRouter(cfg, settings),
        docs=DocumentAnalyzer(cfg, settings),
        fal=FalClient(cfg, settings),
        jobs=JobStore(settings.outputs_dir / "jobs.json"),
    )


def get_app() -> App:
    """La configuración inválida no tumba el servidor: cada herramienta devuelve el error."""
    try:
        return _build_app()
    except ConfigError as e:
        raise ToolError(f"{e}. Corrige config/providers.yaml (se recarga en la siguiente llamada).") from e


async def _safe(fn: Callable[[], Awaitable[str]]) -> str:
    try:
        return await fn()
    except ToolError as e:
        log.info("ToolError: %s", e)
        return format_error(e)
    except Exception as e:  # nunca tumbar el proceso ni devolver trazas
        log.exception("Fallo inesperado en herramienta")
        return format_error(e)


@_tool()
async def ask_model(provider: str, prompt: str, system: str | None = None, model: str | None = None) -> str:
    """Pide a OTRO modelo de lenguaje una respuesta en texto (segunda opinión, comparar enfoques,
    delegar redacción o razonamiento a un modelo concreto).

    Cuándo usarla: quieres la respuesta de un proveedor definido en config/providers.yaml.
    Cuándo NO: para leer archivos locales (usa analyze_documents), para buscar en la web o en X
    (en xai responde como modelo normal y NO busca en X: eso requeriría la Responses API con x_search,
    que no está implementada), ni para tareas que puedes resolver tú mismo sin coste.

    Args:
        provider: nombre definido en config/providers.yaml (list_providers muestra modelos y estado de clave).
        prompt: mensaje del usuario para ese modelo; debe ser autocontenido.
        system: instrucción de sistema opcional.
        model: ID de modelo opcional; si se omite, el modelo por defecto del proveedor.

    Devuelve: el texto de la respuesta seguido de una línea de metadatos (modelo usado, tokens de
    entrada y salida, latencia). Si tarda más de ~22 s devuelve 'PENDIENTE job_id=…' (usa job_status).
    Si falla devuelve 'ERROR: …' con la causa y qué hacer.
    """
    async def run() -> str:
        app = get_app()
        name = provider.strip().lower()
        p = app.router.provider(name)

        app.gasto.comprobar(app.cfg.defaults.presupuesto_diario_usd)
        requested_model = model or p.default_model
        if app.cfg.defaults.presupuesto_diario_usd is not None and requested_model not in p.pricing:
            raise ToolError(f"No hay precio configurado para {name}/{requested_model}; no puedo aplicar "
                            "presupuesto_diario_usd con seguridad. Actualiza pricing en config/providers.yaml.")
        reserva = None
        if app.cfg.defaults.presupuesto_diario_usd is not None:
            precio = p.pricing[requested_model]
            salida_max = p.max_tokens or app.cfg.defaults.max_tokens
            reserva = app.gasto.reservar(app.cfg.defaults.presupuesto_diario_usd,
                                         _peor_caso(_tokens_texto(len(prompt) + len(system or "")), salida_max, precio))

        async def text() -> str:
            try:
                return await answer()
            finally:
                app.gasto.liberar(reserva)

        async def answer() -> str:
            r = await app.router.ask(name, prompt, system, requested_model)
            if not hasattr(r, "cost_usd"):          # dobles de test que solo saben render()
                return r.render()
            coste = r.cost_usd(p)
            modelo_tarifa = r.pricing_model(p)
            app.gasto.anotar(
                "ask_model", name, r.model, r.tokens_in, r.tokens_out, coste, r.latency_s,
                modelo_solicitado=r.requested_model, modelo_tarifa=modelo_tarifa,
            )
            tarifa = f" · tarifa: {modelo_tarifa}" if modelo_tarifa else ""
            estimacion = "" if coste is None else f" · coste ≈ {coste:.5f} USD{tarifa}"
            return r.render() + estimacion

        return await app.jobs.run_with_deadline(
            "ask", name, model or p.default_model, prompt, text(), app.cfg.defaults.tool_deadline_s
        )

    return await _safe(run)


@_tool()
async def contrastar(pregunta: str, proveedores: list[str] | None = None) -> str:
    """Hace la MISMA pregunta a varias IAs a la vez (hasta 3) para ver en qué coinciden y en qué no.

    Cuándo usarla: decisiones con consecuencias (salud, dinero, legal, compras, técnicas) en las que
    una sola respuesta puede equivocarse; antes, dile al usuario cuántas llamadas de pago se harán.
    Cuándo NO: preguntas sencillas que puedes responder tú; nunca para sustituir a un profesional.

    Args:
        pregunta: la pregunta completa y autocontenida.
        proveedores: nombres (deepseek, openai, xai, gemini…); si se omite, los que tengan clave (máx. 3).

    Devuelve: una sección por IA con su respuesta, 'PENDIENTE job_id=…' o 'ERROR: …'. Compáralas tú
    y señala al usuario coincidencias, discrepancias y qué conviene verificar en una fuente fiable.
    Cada IA es una llamada de pago y el tope diario se aplica a todas juntas.
    """
    async def run() -> str:
        app = get_app()
        if proveedores:
            nombres = list(dict.fromkeys(n.strip().lower() for n in proveedores if n.strip()))
        else:
            nombres = [n for n, p in app.cfg.providers.items() if app.settings.key(p.api_key_env)]
        if not nombres:
            raise ToolError("No hay ningún proveedor con clave. Añade al menos una en .env (list_providers lo "
                            "muestra) o responde sin contrastar.")
        if len(nombres) > MAX_CONTRASTE:
            if proveedores:
                raise ToolError(f"Como mucho {MAX_CONTRASTE} proveedores por contraste (cada uno cuesta).")
            nombres = nombres[:MAX_CONTRASTE]
        respuestas = await asyncio.gather(*(ask_model(n, pregunta) for n in nombres))
        partes = [f"## {n}\n{r}" for n, r in zip(nombres, respuestas, strict=True)]
        return (f"Contraste de {len(nombres)} IA(s). Compara las respuestas antes de concluir.\n\n"
                + "\n\n".join(partes))

    return await _safe(run)


@_tool()
async def list_documentos() -> str:
    """Lista los archivos que analyze_documents puede leer (carpetas permitidas), con tamaño, tipo y
    coste máximo estimado de analizarlos. Sin red ni coste.

    Cuándo usarla: el usuario habla de «mi contrato», «la factura» o «el PDF» sin dar ruta, o antes de
    analizar para avisar del coste. Cuándo NO: para leer el contenido (usa analyze_documents).

    Devuelve: una línea por archivo con su nombre relativo (úsalo tal cual en analyze_documents), o
    cómo crear la carpeta si no existe.
    """
    async def run() -> str:
        app = get_app()
        doc = app.cfg.documents
        g = app.cfg.providers.get("gemini")
        precio = g.pricing.get(doc.model) if g else None
        lineas: list[str] = []
        for base in doc.allowed_dirs:
            if not base.is_dir():
                lineas.append(f"(no existe {base}: créala y guarda ahí los documentos)")
                continue
            for f in sorted(base.rglob("*")):
                if len(lineas) >= 200:
                    lineas.append("… (más de 200 archivos; organiza en subcarpetas)")
                    break
                rel = f.relative_to(base)
                if any(part.startswith(".") for part in rel.parts) or not f.is_file():
                    continue
                try:
                    real = check_path(str(f), doc.allowed_dirs, doc.max_file_mb * MB)
                except ToolError:
                    continue      # enlaces que salen de la carpeta o archivos demasiado grandes
                coste = ""
                if precio is not None:
                    tope = (tokens_maximos(real) * precio.input + app.cfg.defaults.max_tokens * precio.output)
                    coste = f" · coste máx. ≈ {tope / 1_000_000:.3f} USD"
                lineas.append(f"{rel.as_posix()} · {real.stat().st_size / 1024:.0f} KB · {guess_mime(real)}{coste}")
        return "\n".join(lineas) if lineas else "No hay documentos en las carpetas permitidas."

    return await _safe(run)


@_tool()
async def analyze_documents(paths: list[str], question: str) -> str:
    """Analiza archivos locales con Gemini (PDF, texto, código, CSV, imágenes) y responde a `question`.

    Cuándo usarla: PDF largos o escaneados, varios documentos a la vez o archivos que no conviene
    leer enteros en tu contexto. Los PDF y los archivos de más de 15 MB se suben con la Files API
    de Gemini; se borran solos a las 48 h.
    Cuándo NO: archivos pequeños de texto o código que puedes leer tú directamente; carpetas fuera
    de documents.allowed_dirs (se rechazan); material confidencial que no deba salir a Google.

    Args:
        paths: rutas de archivos dentro de las carpetas permitidas (máx. 50 MB cada uno): absolutas o
            relativas a una carpeta permitida, p. ej. 'informe.pdf'.
        question: qué quieres saber de los documentos.

    Devuelve: la respuesta de Gemini más una línea de metadatos (modelo, número de archivos, tokens,
    latencia), o 'PENDIENTE job_id=…' si tarda más de ~22 s, o 'ERROR: …'.
    """
    async def run() -> str:
        app = get_app()
        app.gasto.comprobar(app.cfg.defaults.presupuesto_diario_usd)
        if app.cfg.defaults.presupuesto_diario_usd is not None:
            gemini = app.cfg.providers.get("gemini")
            model = app.cfg.documents.model
            if gemini is None or model not in gemini.pricing:
                raise ToolError(f"No hay precio configurado para gemini/{model}; no puedo aplicar "
                                "presupuesto_diario_usd con seguridad. Actualiza pricing en config/providers.yaml.")
        reserva = None
        if app.cfg.defaults.presupuesto_diario_usd is not None:
            entrada = _tokens_texto(len(question)) + sum(_tokens_documento(app, raw) for raw in paths)
            reserva = app.gasto.reservar(app.cfg.defaults.presupuesto_diario_usd, _peor_caso(
                entrada, app.cfg.defaults.max_tokens, app.cfg.providers["gemini"].pricing[app.cfg.documents.model]))

        async def coro() -> str:
            try:
                return await documento()
            finally:
                app.gasto.liberar(reserva)

        async def documento() -> str:
            texto = await app.docs.analyze(paths, question)
            uso = getattr(app.docs, "ultimo_uso", None)
            if uso:
                modelo, tin, tout, lat = uso
                solicitado = app.cfg.documents.model
                g = app.cfg.providers.get("gemini")
                # Misma política que ask_model: la tarifa es la del modelo solicitado; si el proveedor
                # informa otro ID solo se usa la suya cuando coincide con el solicitado.
                precio = g.pricing.get(solicitado) if g else None
                coste = (None if precio is None or tin is None or tout is None
                         else (tin * precio.input + tout * precio.output) / 1_000_000)
                app.gasto.anotar(
                    "analyze_documents", "gemini", modelo, tin, tout, coste, lat,
                    modelo_solicitado=solicitado, modelo_tarifa=solicitado if precio else None,
                )
            return texto
        return await app.jobs.run_with_deadline(
            "docs", "gemini", app.cfg.documents.model, question, coro(), app.cfg.defaults.tool_deadline_s
        )

    return await _safe(run)


@_tool()
async def image_submit(prompt: str, model: str | None = None) -> str:
    """Encola la generación de una imagen en fal.ai y devuelve un job_id al instante.

    Cuándo usarla: hace falta un archivo de imagen nuevo (ilustración, prototipo visual, portada).
    Cuándo NO: para diagramas exactos o gráficos de datos (mejor código: SVG, matplotlib…), ni para
    editar imágenes existentes. Cada sesión tiene un presupuesto máximo de imágenes (por defecto 20).
    El envío no se reintenta automáticamente: un timeout puede ocurrir después de que fal.ai acepte
    la petición; comprueba la cola del proveedor antes de volver a enviarla.

    Args:
        prompt: descripción de la imagen (mejor en inglés para los modelos FLUX).
        model: endpoint de fal opcional (p. ej. fal-ai/flux/schnell, fal-ai/flux-2-pro).

    Devuelve: 'job_id=img-…' y coste estimado si hay una tarifa configurada. Luego llama a
    job_status(job_id) hasta que diga COMPLETADO; entonces devuelve la ruta en outputs/images/.
    """
    async def run() -> str:
        app = get_app()
        m = app.fal.resolve_model(model)
        coste = app.cfg.images.pricing.get(m)
        if app.cfg.defaults.presupuesto_diario_usd is not None and coste is None:
            raise ToolError(f"No hay precio estimado para fal/{m}; no puedo aplicar presupuesto_diario_usd "
                            "con seguridad. Actualiza images.pricing en config/providers.yaml.")
        app.gasto.comprobar(app.cfg.defaults.presupuesto_diario_usd, reserva_usd=coste or 0.0)
        start = time.perf_counter()
        try:
            remote = await asyncio.wait_for(app.fal.submit(prompt, m), app.cfg.defaults.tool_deadline_s)
        except AmbiguousSubmitError:
            app.gasto.anotar("image_submit", "fal", m, None, None, coste, time.perf_counter() - start,
                             imagenes=1, estado="indeterminado")
            raise
        except TimeoutError as e:
            app.fal.submitted += 1
            app.gasto.anotar("image_submit", "fal", m, None, None, coste, time.perf_counter() - start,
                             imagenes=1, estado="indeterminado")
            raise ToolError("Timeout al enviar la imagen; pudo aceptarse. No se reintentó para evitar "
                            "duplicados. Comprueba la cola de fal.ai antes de volver a enviarla.") from e
        app.gasto.anotar("image_submit", "fal", m, None, None, coste, time.perf_counter() - start,
                         imagenes=1, estado="encolada")
        job = app.jobs.create("image", "fal", m, prompt, remote=remote)
        estimate = "" if coste is None else f"\ncoste estimado ≈ {coste:.4f} USD"
        return (f"job_id={job.job_id}\nmodelo={m}{estimate}\n"
                f"Consulta el estado con job_status('{job.job_id}').")

    return await _safe(run)


def _peor_caso(tokens_entrada: int, salida_max: int, precio) -> float:
    """Coste máximo razonable para reservar antes de llamar: la entrada estimada por lo alto y toda
    la salida permitida."""
    return ((tokens_entrada + 64) * precio.input + salida_max * precio.output) / 1_000_000


def _tokens_texto(caracteres: int) -> int:
    """~4 caracteres por token de media; se cuentan 2 para no quedarse nunca corto."""
    return caracteres // 2


def _tokens_documento(app: App, raw: str) -> int:
    """Tokens máximos de un documento ya validado contra allowed_dirs (0 si no pasa: analyze dará el error)."""
    try:
        return tokens_maximos(check_path(raw, app.cfg.documents.allowed_dirs, app.cfg.documents.max_file_mb * MB))
    except (ToolError, OSError):
        return 0


def _render(job: JobRecord) -> str:
    if job.status == "FALLIDO":
        return f"FALLIDO job_id={job.job_id}\n{job.error}"
    if job.path:
        paths = [job.path, *job.extra_paths]
        return f"COMPLETADO job_id={job.job_id}\n" + "\n".join(f"ruta: {p}" for p in paths)
    return f"COMPLETADO job_id={job.job_id}\n\n{job.result}"


async def _poll_fal(app: App, job: JobRecord) -> str:
    assert job.remote is not None
    st = await app.fal.status(job.remote)
    status = st.get("status", "?")
    if status in ("IN_QUEUE", "IN_PROGRESS"):
        pos = f", posición en cola {st['queue_position']}" if st.get("queue_position") is not None else ""
        return f"EN_CURSO job_id={job.job_id} ({status}{pos}, {job.elapsed()})"
    if status != "COMPLETED":
        return f"EN_CURSO job_id={job.job_id} (estado de fal: {status})"
    if st.get("error"):
        kind = st.get("error_type") or "error"
        app.jobs.finish(job, error=f"ERROR: fal.ai no generó la imagen ({kind}: {st['error']}).")
    else:
        result = await app.fal.result(job.remote)
        saved = await app.fal.download_images(result, app.settings.outputs_dir / "images", job.prompt)
        app.jobs.finish(job, result="ok", path=str(saved[0]), extra_paths=[str(p) for p in saved[1:]])
    return _render(job)


@_tool()
async def job_status(job_id: str) -> str:
    """Consulta un trabajo largo (imagen, o texto/documento que devolvió PENDIENTE).

    Cuándo usarla: después de image_submit, o cuando otra herramienta devolvió 'PENDIENTE job_id=…'.
    Espera unos segundos entre consultas; las imágenes suelen tardar entre 2 y 30 s.

    Devuelve: 'EN_CURSO …' (con posición en cola si la hay), 'COMPLETADO …' con el texto o con
    'ruta: <archivo>', o 'FALLIDO …' con el motivo.
    """
    async def run() -> str:
        app = get_app()
        job = app.jobs.get(job_id)
        if job is None:
            raise ToolError(f"job_id desconocido: '{job_id}'. Usa list_jobs para ver los recientes.")
        if job.done:
            return _render(job)
        if job.remote is None:
            return f"EN_CURSO job_id={job.job_id} ({job.kind}, {job.elapsed()})"
        try:
            out = await asyncio.wait_for(_poll_fal(app, job), app.cfg.defaults.tool_deadline_s)
        except TimeoutError:
            return f"EN_CURSO job_id={job.job_id} (fal no respondió a tiempo; vuelve a consultar)"
        except ToolError as e:
            job.fallos += 1
            if job.fallos >= MAX_FALLOS:
                app.jobs.finish(job, error=f"ERROR: {MAX_FALLOS} consultas fallidas seguidas; último error: {e}")
                return _render(job)
            app.jobs.save()
            raise ToolError(f"{e} (intento {job.fallos}/{MAX_FALLOS}; vuelve a consultar)") from e
        if job.fallos and not job.done:
            job.fallos = 0
            app.jobs.save()
        return out

    return await _safe(run)


@_tool()
async def list_jobs(limit: int = 10) -> str:
    """Lista los últimos trabajos largos (imágenes y tareas que pasaron a segundo plano), del más reciente
    al más antiguo, con estado, modelo, fecha, inicio del prompt y ruta del resultado.

    Cuándo usarla: para recuperar un job_id olvidado o ver qué imágenes se generaron.
    Devuelve: una línea por trabajo, o 'No hay trabajos registrados.'.
    """
    async def run() -> str:
        app = get_app()
        jobs = app.jobs.latest(max(1, min(limit, 100)))
        if not jobs:
            return "No hay trabajos registrados."
        lines = []
        for j in jobs:
            prompt = j.prompt if len(j.prompt) <= 50 else j.prompt[:50] + "…"
            where = f" · {j.path}" if j.path else ""
            lines.append(f"{j.job_id} · {j.status} · {j.provider}/{j.model} · {j.created_at} · \"{prompt}\"{where}")
        return "\n".join(lines)

    return await _safe(run)


@_tool()
async def list_providers() -> str:
    """Lista proveedores y modelos configurados, si su clave está en .env y los límites activos.

    Cuándo usarla: antes de elegir provider/model en ask_model o si una herramienta dice que falta
    una clave. No hace llamadas de red ni gasta créditos.
    """
    async def run() -> str:
        app = get_app()
        s, d = app.settings, app.cfg.defaults

        def ok(env: str) -> str:
            return "ok" if s.key(env) else f"falta {env}"

        lines = [f"{n} [{ok(p.api_key_env)}] defecto={p.default_model} · modelos: {', '.join(p.models)}"
                 for n, p in app.cfg.providers.items()]
        doc, img = app.cfg.documents, app.cfg.images
        carpetas = ", ".join(str(p) + ("" if p.is_dir() else " (no existe: créala)") for p in doc.allowed_dirs)
        lines.append(f"analyze_documents [{ok(doc.api_key_env)}] modelo={doc.model} · máx {doc.max_file_mb:.0f} MB "
                     f"· carpetas: {carpetas}")
        lines.append(f"image_submit [{ok(img.api_key_env)}] defecto={img.default_model} · encoladas o ambiguas "
                     f"{app.fal.submitted}/{img.max_images_per_session} esta sesión")
        lines.append(f"límites: max_tokens={d.max_tokens} · timeout={d.timeout_s:.0f} s · plazo herramienta="
                     f"{d.tool_deadline_s:.0f} s · reintentos={d.max_retries} · presupuesto diario="
                     + ("sin tope" if d.presupuesto_diario_usd is None else
                        f"{app.gasto.hoy_usd():.4f}/{d.presupuesto_diario_usd:.2f} USD"))
        return "\n".join(lines)

    return await _safe(run)


@_tool()
async def consumo(dias: int = 30) -> str:
    """Gasto estimado registrado (modelos, documentos e imágenes) y el de hoy frente al tope diario.
    Sin red ni coste.

    Cuándo usarla: antes de una tanda de llamadas de pago, para decidir si merece la pena otro modelo,
    o si una herramienta responde que el presupuesto diario está agotado.
    Cuándo NO: para el gasto de Claude Code (eso lo mide JARVIS con `autonomo.py consumo`).

    Args:
        dias: ventana en días (por defecto 30).

    Devuelve: total, llamadas, tokens e imágenes por proveedor/modelo, con coste estimado según
    config/providers.yaml (los modelos sin precio se marcan).
    """
    async def run() -> str:
        app = get_app()
        return app.gasto.resumen(max(1, int(dias)), app.cfg.defaults.presupuesto_diario_usd)

    return await _safe(run)


_registros: dict[Path, tuple[float, Registro]] = {}


def get_skills() -> Registro:
    """Un registro por carpeta; se recarga si cambia algún archivo de skills/."""
    carpeta = get_app().cfg.skills.dir
    marca = max((p.stat().st_mtime for p in carpeta.rglob("*") if p.is_file()), default=0.0)
    previo = _registros.get(carpeta)
    if previo is None or previo[0] != marca:
        _registros[carpeta] = (marca, Registro(carpeta))
    return _registros[carpeta][1]


@_tool()
async def skills_buscar(consulta: str, repo: str | None = None, lenguaje: str | None = None,
                        tipo_tarea: str | None = None, riesgo: str | None = None, maximo: int = SKILLS_MAX) -> str:
    """Busca en el registro de skills (skills/<id>/SKILL.md + skill.json) las que sirven para una tarea.
    Sin red ni coste.

    Cuándo usarla: antes de investigar, implementar, corregir o revisar, para cargar solo el
    procedimiento que aplica (en vez de instrucciones largas fijas).
    Cuándo NO: para conocimiento general (usa cerebro_buscar).

    Args:
        consulta: la tarea en una frase (p. ej. el título y el problema de la idea).
        repo, lenguaje, tipo_tarea: filtros (tipo_tarea: investigar | implementar | corregir | revisar…).
        riesgo: trivial | routine | ambiguous | high_risk; descarta skills de más riesgo que la tarea.
        maximo: como mucho 5.

    Devuelve: skill://id/versión, estado, riesgo y descripción de cada una (promoted primero), las
    descartadas con motivo (p. ej. falta un binario en este equipo) o «Ninguna skill relevante».
    Nunca devuelve skills draft ni deprecated.
    """
    async def run() -> str:
        if riesgo and riesgo not in ("trivial", "routine", "ambiguous", "high_risk"):
            raise ToolError("riesgo debe ser trivial, routine, ambiguous o high_risk")
        return get_skills().texto_busqueda(consulta, repo, lenguaje, tipo_tarea, riesgo, maximo)

    return await _safe(run)


@_tool()
async def skills_leer(skill_id: str) -> str:
    """Lee una skill completa: instrucciones y contrato (entradas, salidas, precondiciones, verificación).
    Sin red ni coste.

    Cuándo usarla: después de skills_buscar, para la skill que vas a aplicar.
    Cuándo NO: para buscar (usa skills_buscar).

    Args:
        skill_id: id o URI (p. ej. jarvis-implementar o skill://jarvis-implementar/1.0.0).
    """
    async def run() -> str:
        try:
            return get_skills().leer(skill_id)
        except SkillError as e:
            raise ToolError(str(e)) from e

    return await _safe(run)


_cerebros: dict[Path, Cerebro] = {}


def get_cerebro() -> Cerebro:
    """Un Cerebro por carpeta configurada; se recarga solo si cambia algún archivo."""
    carpeta = get_app().cfg.cerebro.dir
    if carpeta not in _cerebros:
        _cerebros[carpeta] = Cerebro(carpeta)
    return _cerebros[carpeta]


async def _cerebro_safe(fn: Callable[[Cerebro], str]) -> str:
    async def run() -> str:
        try:
            return fn(get_cerebro())
        except CerebroError as e:
            raise ToolError(f"cerebro: {e}") from e

    return await _safe(run)


@_tool()
async def cerebro_indice(con_resumen: bool = False) -> str:
    """Índice de la base de conocimiento local (pilares y temas), sin red ni coste.

    Cuándo usarla: antes de leer nada del cerebro, para ver qué hay y elegir el tema concreto.
    Con con_resumen=true añade una línea de resumen por tema (más largo).

    Devuelve: una línea por pilar '[id] Título — resumen' y debajo sus temas.
    """
    return await _cerebro_safe(lambda c: c.indice(con_resumen))


@_tool()
async def cerebro_leer(ref: str) -> str:
    """Lee un tema (o el índice de un pilar) de la base de conocimiento local.

    Cuándo usarla: ya sabes qué tema necesitas (por cerebro_indice o cerebro_buscar).
    Cuándo NO: para leer el pilar entero tema a tema; elige solo el que haga falta.

    Args:
        ref: 'pilar/tema' (p. ej. 'guias/implementar'), el id del tema, el de un pilar o su título.

    Devuelve: el texto del tema, recortado a cerebro.max_chars; si ref es un pilar, la lista de
    sus temas. Si no existe, 'ERROR: …' con los temas más parecidos.
    """
    def leer(c: Cerebro) -> str:
        texto = c.leer(ref)
        tope = get_app().cfg.cerebro.max_chars
        return texto if len(texto) <= tope else texto[:tope] + f"\n[… recortado a {tope} caracteres]"

    return await _cerebro_safe(leer)


@_tool()
async def cerebro_buscar(consulta: str, maximo: int = 3) -> str:
    """Busca por palabras (BM25, sin tildes ni mayúsculas) en la base de conocimiento local.

    Cuándo usarla: no sabes en qué tema está algo. Después lee el tema con cerebro_leer.

    Args:
        consulta: palabras clave.
        maximo: número de temas a devolver (1-10).

    Devuelve: una línea por tema con su referencia, resumen y puntuación, más hasta dos líneas
    del cuerpo que contienen las palabras.
    """
    return await _cerebro_safe(lambda c: c.buscar(consulta, maximo))


def main() -> None:
    settings = get_settings()
    register_secrets(settings.secrets())
    setup_logging(settings.log_file, settings.log_level)
    try:
        app = _build_app()
        missing = [f"{n} ({p.api_key_env})" for n, p in app.cfg.providers.items() if not settings.key(p.api_key_env)]
        if not settings.key(app.cfg.images.api_key_env):
            missing.append(f"imágenes ({app.cfg.images.api_key_env})")
        log.info("orquesta-mcp arrancando (stdio). Configuración válida.")
        if missing:
            log.warning("Sin clave (sus herramientas devolverán error): %s", ", ".join(missing))
    except ConfigError as e:
        log.error("Configuración inválida: %s. El servidor arranca igualmente; "
                  "las herramientas devolverán el error.", e)
    aplicar_perfil(settings.herramientas)
    mcp.run("stdio")


def aplicar_perfil(perfil: str) -> None:
    """basico deja solo BASICO; cualquier otro valor (completo) deja todas."""
    if perfil.strip().lower() != "basico":
        return
    for nombre in set(TITULOS) - BASICO:
        mcp.remove_tool(nombre)
    log.info("Perfil básico: %d herramientas", len(BASICO))


from . import recetas  # noqa: E402  (registra los prompts en mcp)

recetas.registrar(mcp)
