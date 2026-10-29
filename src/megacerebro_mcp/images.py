"""Generación de imágenes con la cola HTTP de fal.ai (submit -> status -> result)."""

import logging
import re
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .retry import ToolError, with_retries
from .settings import ProvidersConfig, Settings

log = logging.getLogger(__name__)

MODEL_RE = re.compile(r"^[\w.-]+(/[\w.-]+)+$")
EXT_BY_MIME = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}


class FalClient:
    def __init__(self, cfg: ProvidersConfig, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self.cfg = cfg.images
        self.settings = settings
        self._http = httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=10.0), transport=transport, follow_redirects=True
        )

    async def _call(self, method: str, url: str, auth: bool = True, **kw) -> httpx.Response:
        key = self.settings.key(self.cfg.api_key_env)
        if not key:
            raise ToolError(f"Falta {self.cfg.api_key_env} en .env.")
        headers = {"Authorization": f"Key {key}"} if auth else None

        async def once():
            r = await self._http.request(method, url, headers=headers, **kw)
            r.raise_for_status()
            return r

        return await with_retries(
            once, attempts=self.settings.max_retries + 1, base=self.settings.retry_base_s, what=f"fal {method}"
        )

    async def submit(self, prompt: str, model: str | None) -> dict:
        model = (model or self.cfg.default_model).strip().strip("/")
        if not MODEL_RE.match(model) or ".." in model:
            raise ToolError(f"Modelo de fal.ai no válido: '{model}' (formato esperado: owner/app[/ruta]).")
        r = await self._call("POST", f"{self.cfg.queue_url}/{model}", json={"prompt": prompt})
        data = r.json()
        for k in ("request_id", "status_url", "response_url"):
            if k not in data:
                raise ToolError(f"Respuesta de fal.ai sin '{k}': {data}")
        return {"model": model, **{k: data[k] for k in ("request_id", "status_url", "response_url")}}

    async def status(self, job: dict) -> dict:
        return (await self._call("GET", job["status_url"])).json()

    async def result(self, job: dict) -> dict:
        return (await self._call("GET", job["response_url"])).json()

    async def download_images(self, result: dict, outputs: Path, stem: str) -> list[Path]:
        images = result.get("images") or ([result["image"]] if result.get("image") else [])
        if not images:
            raise ToolError(f"fal.ai terminó sin imágenes: {str(result)[:500]}")
        outputs.mkdir(parents=True, exist_ok=True)
        saved = []
        for i, img in enumerate(images):
            url = img["url"] if isinstance(img, dict) else img
            if url.startswith("data:"):
                raise ToolError("fal.ai devolvió data URI; usa un modelo que devuelva URL.")
            r = await self._call("GET", url, auth=False)  # CDN: no se envía la clave
            mime = (img.get("content_type") if isinstance(img, dict) else None) or r.headers.get("content-type", "")
            ext = EXT_BY_MIME.get(mime.split(";")[0].strip()) or Path(urlparse(url).path).suffix or ".png"
            dest = outputs / f"{stem}{'' if len(images) == 1 else f'_{i}'}{ext}"
            dest.write_bytes(r.content)
            saved.append(dest.resolve())
        return saved
