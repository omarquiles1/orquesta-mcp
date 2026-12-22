"""Generación de imágenes con la cola HTTP de fal.ai (submit -> status -> result)."""

import logging
import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from .retry import ToolError, explain, status_of, with_retries
from .settings import ProvidersConfig, Settings

log = logging.getLogger(__name__)

PROVIDER = "fal"
MODEL_RE = re.compile(r"^[\w.-]+(/[\w.-]+)+$")
EXT_BY_MIME = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}


class AmbiguousSubmitError(ToolError):
    """Un envío de imagen pudo aceptarse, pero el cliente no recibió su confirmación."""


def slugify(text: str, max_len: int = 40) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug[:max_len].rstrip("-") or "imagen"


def unique_path(folder: Path, stem: str, ext: str) -> Path:
    dest = folder / f"{stem}{ext}"
    n = 2
    while dest.exists():
        dest = folder / f"{stem}-{n}{ext}"
        n += 1
    return dest


class FalClient:
    def __init__(self, cfg: ProvidersConfig, settings: Settings,
                 transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.cfg = cfg.images
        self.defaults = cfg.defaults
        self.settings = settings
        self.submitted = 0  # imágenes encoladas en esta sesión (proceso del servidor)
        self._transport = transport
        self._client: httpx.AsyncClient | None = None

    @property
    def _http(self) -> httpx.AsyncClient:
        # Perezoso: crear el cliente carga certificados SSL (~0,5 s en Windows).
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.cfg.timeout_s, connect=min(5.0, self.cfg.timeout_s)),
                transport=self._transport,
                follow_redirects=True,
            )
        return self._client

    def _key(self) -> str:
        key = self.settings.key(self.cfg.api_key_env)
        if not key:
            raise ToolError(f"Falta {self.cfg.api_key_env} en .env (imágenes). Añádela y reinicia el servidor (/mcp).")
        return key

    async def _call(self, method: str, url: str, *, auth: bool = True, model: str | None = None,
                    **kw: Any) -> httpx.Response:
        headers = {"Authorization": f"Key {self._key()}"} if auth else None

        async def once() -> httpx.Response:
            r = await self._http.request(method, url, headers=headers, follow_redirects=method != "POST", **kw)
            r.raise_for_status()
            return r

        try:
            if method == "POST":
                return await once()
            return await with_retries(once, retries=self.defaults.max_retries, base=self.defaults.retry_base_s,
                                      what=f"fal {method}")
        except Exception as e:
            message = explain(e, provider=PROVIDER, key_env=self.cfg.api_key_env, model=model,
                              timeout_s=self.cfg.timeout_s,
                              retries=0 if method == "POST" else self.defaults.max_retries)
            if method == "POST":
                status = status_of(e)
                ambiguous = isinstance(e, httpx.TransportError) or (status is not None and status >= 500)
                if ambiguous:
                    raise AmbiguousSubmitError(
                        f"{message} El envío pudo aceptarse; no se reintentó para evitar duplicados. "
                        "Comprueba la cola de fal.ai antes de volver a enviarlo."
                    ) from e
                raise ToolError(f"{message} No se reintentó automáticamente para evitar duplicados.") from e
            raise ToolError(message) from e

    def resolve_model(self, model: str | None) -> str:
        model = (model or self.cfg.default_model).strip().strip("/")
        if not MODEL_RE.match(model) or ".." in model:
            raise ToolError(f"Modelo de fal.ai no válido: '{model}'. "
                            "Formato: owner/app[/ruta], p. ej. fal-ai/flux/schnell.")
        return model

    async def submit(self, prompt: str, model: str) -> dict[str, str]:
        """Encola la petición. Devuelve request_id, status_url y response_url."""
        limit = self.cfg.max_images_per_session
        if self.submitted >= limit:
            raise ToolError(f"Presupuesto de imágenes de esta sesión agotado ({limit}). "
                            "Sube images.max_images_per_session en config/providers.yaml o reinicia el servidor.")
        self._key()
        try:
            r = await self._call("POST", f"{self.cfg.queue_url}/{model}", json={"prompt": prompt}, model=model)
            data = r.json()
            if not isinstance(data, dict):
                raise AmbiguousSubmitError(
                    "fal.ai aceptó el envío pero devolvió una respuesta inválida; comprueba la cola antes "
                    "de volver a enviarlo."
                )
            missing = [k for k in ("request_id", "status_url", "response_url") if k not in data]
            invalid = [k for k in ("request_id", "status_url", "response_url")
                       if k in data and (not isinstance(data[k], str) or not data[k])]
            if missing or invalid:
                raise AmbiguousSubmitError(
                    f"fal.ai aceptó el envío pero faltan {missing} o son inválidos {invalid}; "
                    "comprueba la cola antes "
                    "de volver a enviarlo."
                )
        except ValueError as e:
            self.submitted += 1
            raise AmbiguousSubmitError(
                "fal.ai aceptó el envío pero devolvió JSON inválido; comprueba la cola antes de volver a enviarlo."
            ) from e
        except AmbiguousSubmitError:
            self.submitted += 1
            raise
        self.submitted += 1
        return {k: str(data[k]) for k in ("request_id", "status_url", "response_url")}

    async def status(self, remote: dict[str, str]) -> dict[str, Any]:
        return (await self._call("GET", remote["status_url"])).json()

    async def result(self, remote: dict[str, str]) -> dict[str, Any]:
        return (await self._call("GET", remote["response_url"])).json()

    async def download_images(self, result: dict[str, Any], folder: Path, prompt: str) -> list[Path]:
        """Descarga las imágenes a folder/AAAAMMDD-HHMMSS_slug.ext. Nunca devuelve base64."""
        images = result.get("images") or ([result["image"]] if result.get("image") else [])
        if not images:
            raise ToolError("fal.ai terminó sin devolver imágenes. Prueba otro prompt o modelo.")
        folder.mkdir(parents=True, exist_ok=True)
        stem = f"{datetime.now():%Y%m%d-%H%M%S}_{slugify(prompt)}"
        saved: list[Path] = []
        for img in images:
            url = img["url"] if isinstance(img, dict) else str(img)
            if url.startswith("data:"):
                raise ToolError("fal.ai devolvió la imagen en base64 (data URI); usa un modelo que devuelva URL.")
            r = await self._call("GET", url, auth=False)  # CDN: no se envía la clave
            mime = (img.get("content_type") if isinstance(img, dict) else None) or r.headers.get("content-type", "")
            ext = EXT_BY_MIME.get(mime.split(";")[0].strip()) or Path(urlparse(url).path).suffix or ".png"
            dest = unique_path(folder, stem, ext)
            dest.write_bytes(r.content)
            saved.append(dest.resolve())
        return saved
