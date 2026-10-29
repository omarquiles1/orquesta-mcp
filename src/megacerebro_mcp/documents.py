"""analyze_documents: Gemini con google-genai; PDFs y archivos grandes por la Files API."""

import asyncio
import logging
import mimetypes
from pathlib import Path

from google import genai
from google.genai import types

from .retry import ToolError, with_retries
from .settings import ProvidersConfig, Settings

log = logging.getLogger(__name__)

TEXT_SUFFIXES = {".txt", ".md", ".csv", ".json", ".py", ".m", ".tex", ".yaml", ".yml", ".xml", ".html", ".log"}


def guess_mime(path: Path) -> str:
    if path.suffix.lower() in TEXT_SUFFIXES:
        return "text/plain"
    return mimetypes.guess_type(path.name)[0] or "application/octet-stream"


class DocumentAnalyzer:
    def __init__(self, cfg: ProvidersConfig, settings: Settings, client_factory=None):
        self.cfg = cfg.documents
        self.settings = settings
        self._factory = client_factory or (lambda key: genai.Client(api_key=key))

    async def _retry(self, fn, what):
        return await with_retries(
            fn, attempts=self.settings.max_retries + 1, base=self.settings.retry_base_s, what=what
        )

    async def _upload(self, client, path: Path, mime: str):
        f = await self._retry(
            lambda: client.aio.files.upload(
                file=str(path), config=types.UploadFileConfig(mime_type=mime, display_name=path.name)
            ),
            what=f"upload {path.name}",
        )
        # Espera a que Gemini termine de procesar el archivo.
        for _ in range(120):
            state = getattr(getattr(f, "state", None), "name", None) or str(getattr(f, "state", ""))
            if "FAILED" in state:
                raise ToolError(f"Gemini no pudo procesar {path.name}.")
            if "PROCESSING" not in state:
                return f
            await asyncio.sleep(1)
            f = await self._retry(lambda: client.aio.files.get(name=f.name), what=f"estado {path.name}")
        raise ToolError(f"{path.name} sigue en proceso tras 2 min.")

    async def analyze(self, paths: list[str], question: str) -> str:
        if not paths:
            raise ToolError("paths está vacío.")
        files = []
        for p in paths:
            path = Path(p).expanduser().resolve()
            if not path.is_file():
                raise ToolError(f"No existe el archivo: {path}")
            files.append(path)

        key = self.settings.key(self.cfg.api_key_env)
        if not key:
            raise ToolError(f"Falta {self.cfg.api_key_env} en .env.")
        client = self._factory(key)

        inline_max = self.cfg.inline_max_mb * 1024 * 1024
        parts = []
        for path in files:
            mime = guess_mime(path)
            if mime == "application/pdf" or path.stat().st_size > inline_max:
                log.info("Subiendo %s por la Files API (%s)", path.name, mime)
                parts.append(await self._upload(client, path, mime))
            else:
                parts.append(types.Part.from_bytes(data=path.read_bytes(), mime_type=mime))
            parts.append(f"(archivo anterior: {path.name})")

        resp = await self._retry(
            lambda: client.aio.models.generate_content(model=self.cfg.model, contents=[*parts, question]),
            what=f"gemini/{self.cfg.model}",
        )
        text = getattr(resp, "text", None)
        if not text:
            raise ToolError("Gemini devolvió una respuesta vacía (posible bloqueo de seguridad).")
        return text
