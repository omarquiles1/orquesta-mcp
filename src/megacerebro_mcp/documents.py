"""analyze_documents: Gemini con el SDK google-genai (no el endpoint compatible con OpenAI).

Los PDF y los archivos grandes van por la Files API; el resto, inline. Solo se aceptan
rutas dentro de documents.allowed_dirs.
"""

import asyncio
import logging
import mimetypes
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types

from .retry import ToolError, explain, with_retries
from .settings import ProvidersConfig, Settings

log = logging.getLogger(__name__)

PROVIDER = "gemini (documentos)"
TEXT_SUFFIXES = {".txt", ".md", ".csv", ".json", ".py", ".m", ".tex", ".yaml", ".yml", ".xml", ".html", ".log"}
MB = 1024 * 1024


def guess_mime(path: Path) -> str:
    if path.suffix.lower() in TEXT_SUFFIXES:
        return "text/plain"
    return mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def check_path(raw: str, allowed_dirs: list[Path], max_bytes: float) -> Path:
    """Resuelve la ruta y exige que esté dentro de allowed_dirs, exista y no supere el tamaño."""
    path = Path(raw).expanduser()
    if not path.is_absolute():
        raise ToolError(f"Ruta relativa no admitida: '{raw}'. Usa una ruta absoluta.")
    resolved = path.resolve()  # sigue enlaces simbólicos y elimina '..'
    if not any(resolved.is_relative_to(d) for d in allowed_dirs):
        allowed = ", ".join(str(d) for d in allowed_dirs)
        raise ToolError(f"Ruta fuera de las carpetas permitidas: {resolved}. Permitidas: {allowed} "
                        "(documents.allowed_dirs en config/providers.yaml).")
    if not resolved.is_file():
        raise ToolError(f"No existe el archivo: {resolved}")
    size = resolved.stat().st_size
    if size > max_bytes:
        raise ToolError(f"{resolved.name} ocupa {size / MB:.1f} MB y el máximo es {max_bytes / MB:.0f} MB "
                        "(documents.max_file_mb).")
    return resolved


class DocumentAnalyzer:
    def __init__(self, cfg: ProvidersConfig, settings: Settings,
                 client_factory: Callable[[str], Any] | None = None) -> None:
        self.cfg = cfg.documents
        self.defaults = cfg.defaults
        self.settings = settings
        timeout_ms = int(self.cfg.timeout_s * 1000)
        self._factory = client_factory or (
            lambda key: genai.Client(api_key=key, http_options=types.HttpOptions(timeout=timeout_ms))
        )

    async def _retry(self, fn: Callable[[], Any], what: str) -> Any:
        return await with_retries(fn, retries=self.defaults.max_retries, base=self.defaults.retry_base_s, what=what)

    async def _upload(self, client: Any, path: Path, mime: str) -> Any:
        f = await self._retry(
            lambda: client.aio.files.upload(
                file=str(path), config=types.UploadFileConfig(mime_type=mime, display_name=path.name)
            ),
            what=f"upload {path.name}",
        )
        # Gemini procesa el archivo antes de poder usarlo (PROCESSING -> ACTIVE).
        for _ in range(120):
            state = getattr(getattr(f, "state", None), "name", None) or str(getattr(f, "state", ""))
            if "FAILED" in state:
                raise ToolError(f"Gemini no pudo procesar {path.name} (estado FAILED). ¿Está dañado o protegido?")
            if "PROCESSING" not in state:
                return f
            await asyncio.sleep(1)
            f = await self._retry(lambda name=f.name: client.aio.files.get(name=name), what=f"estado {path.name}")
        raise ToolError(f"{path.name} sigue en proceso en Gemini tras 2 min.")

    async def analyze(self, paths: list[str], question: str) -> str:
        if not paths:
            raise ToolError("paths está vacío: pasa al menos una ruta absoluta.")
        files = [check_path(p, self.cfg.allowed_dirs, self.cfg.max_file_mb * MB) for p in paths]

        key = self.settings.key(self.cfg.api_key_env)
        if not key:
            raise ToolError(f"Falta {self.cfg.api_key_env} en .env (analyze_documents). Añádela y reinicia (/mcp).")
        client = self._factory(key)

        start = time.perf_counter()
        try:
            parts: list[Any] = []
            for path in files:
                mime = guess_mime(path)
                if mime == "application/pdf" or path.stat().st_size > self.cfg.inline_max_mb * MB:
                    log.info("Subiendo %s por la Files API (%s)", path.name, mime)
                    parts.append(await self._upload(client, path, mime))
                else:
                    parts.append(types.Part.from_bytes(data=path.read_bytes(), mime_type=mime))
                parts.append(f"(archivo anterior: {path.name})")

            resp = await self._retry(
                lambda: client.aio.models.generate_content(model=self.cfg.model, contents=[*parts, question]),
                what=f"gemini/{self.cfg.model}",
            )
        except ToolError:
            raise
        except Exception as e:
            raise ToolError(explain(e, provider=PROVIDER, key_env=self.cfg.api_key_env, model=self.cfg.model,
                                    timeout_s=self.cfg.timeout_s, retries=self.defaults.max_retries)) from e

        text = getattr(resp, "text", None)
        if not text:
            raise ToolError("Gemini devolvió una respuesta vacía (posible bloqueo de seguridad). "
                            "Reformula la pregunta.")
        usage = getattr(resp, "usage_metadata", None)
        tin = getattr(usage, "prompt_token_count", None) or "?"
        tout = getattr(usage, "candidates_token_count", None) or "?"
        latency = time.perf_counter() - start
        # Para el registro de gasto (server.analyze_documents): (modelo, entrada, salida, latencia).
        self.ultimo_uso = (self.cfg.model, tin if isinstance(tin, int) else None,
                           tout if isinstance(tout, int) else None, latency)
        return (f"{text}\n\n---\nmodelo: {self.cfg.model} (gemini) · archivos: {len(files)} · "
                f"tokens: {tin} entrada / {tout} salida · latencia: {latency:.1f} s")
