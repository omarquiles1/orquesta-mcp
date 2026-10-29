"""Reintentos con backoff exponencial y errores legibles para el orquestador."""

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable

import httpx
import httpx2  # lo usan openai 3.x y google-genai 2.x
import openai

log = logging.getLogger(__name__)

TRANSPORT_ERRORS = (httpx.TransportError, httpx2.TransportError, openai.APIConnectionError, TimeoutError)


class ToolError(Exception):
    """Error esperado (configuración, entrada). Se muestra tal cual."""


def status_of(exc: BaseException) -> int | None:
    if isinstance(exc, (httpx.HTTPStatusError, httpx2.HTTPStatusError)):
        return exc.response.status_code
    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int):
            return value
    return None


def is_retryable(exc: BaseException) -> bool:
    status = status_of(exc)
    if status is not None:
        return status == 429 or status >= 500
    return isinstance(exc, TRANSPORT_ERRORS)


async def with_retries[T](
    fn: Callable[[], Awaitable[T]], *, attempts: int, base: float = 0.5, cap: float = 8.0, what: str = ""
) -> T:
    for i in range(attempts):
        try:
            return await fn()
        except Exception as e:
            if i == attempts - 1 or not is_retryable(e):
                raise
            delay = min(cap, base * 2**i) * (0.5 + random.random() / 2)
            log.warning("%s: intento %d/%d falló (%s); reintento en %.1fs", what, i + 1, attempts, describe(e), delay)
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")


def describe(exc: BaseException) -> str:
    if isinstance(exc, ToolError):
        return str(exc)
    status = status_of(exc)
    msg = str(exc).strip() or exc.__class__.__name__
    if len(msg) > 800:
        msg = msg[:800] + "…"
    tag = exc.__class__.__name__ + (f" {status}" if status else "")
    hint = {
        401: " (clave inválida o ausente)",
        403: " (sin permiso para este modelo/recurso)",
        404: " (modelo o recurso no encontrado: revisa config/providers.yaml)",
        429: " (límite de cuota/velocidad; agotados los reintentos)",
    }.get(status or 0, "")
    return f"[{tag}]{hint} {msg}"


def format_error(exc: BaseException) -> str:
    return f"ERROR {describe(exc)}"
