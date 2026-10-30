"""Reintentos con backoff exponencial y traducción de errores a mensajes accionables."""

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable

import httpx
import httpx2  # lo usan openai 3.x y google-genai 2.x
import openai

from .log import mask_secrets

log = logging.getLogger(__name__)

TIMEOUT_ERRORS = (httpx.TimeoutException, httpx2.TimeoutException, openai.APITimeoutError, TimeoutError)
NETWORK_ERRORS = (httpx.TransportError, httpx2.TransportError, openai.APIConnectionError)


class ToolError(Exception):
    """Error esperado y ya redactado para el orquestador. Se muestra tal cual."""


def status_of(exc: BaseException) -> int | None:
    if isinstance(exc, (httpx.HTTPStatusError, httpx2.HTTPStatusError)):
        return exc.response.status_code
    for attr in ("status_code", "code"):
        value = getattr(exc, attr, None)
        if isinstance(value, int) and 100 <= value < 600:
            return value
    return None


def is_retryable(exc: BaseException) -> bool:
    """Solo 429, 5xx y fallos de red/timeout. Nunca 400/401/403/404."""
    status = status_of(exc)
    if status is not None:
        return status == 429 or status >= 500
    return isinstance(exc, (*TIMEOUT_ERRORS, *NETWORK_ERRORS))


async def with_retries[T](
    fn: Callable[[], Awaitable[T]], *, retries: int, base: float = 0.5, cap: float = 8.0, what: str = ""
) -> T:
    """Ejecuta fn con hasta `retries` reintentos (backoff exponencial con jitter)."""
    for attempt in range(retries + 1):
        try:
            return await fn()
        except Exception as e:
            if attempt == retries or not is_retryable(e):
                raise
            delay = min(cap, base * 2**attempt) * (0.5 + random.random() / 2)
            log.warning("%s: intento %d/%d falló (%s); reintento en %.1fs",
                        what, attempt + 1, retries + 1, short_detail(e), delay)
            await asyncio.sleep(delay)
    raise AssertionError("unreachable")


def short_detail(exc: BaseException, limit: int = 300) -> str:
    """Mensaje del proveedor, sin trazas, enmascarado y recortado."""
    detail = None
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error", body)
        detail = err.get("message") if isinstance(err, dict) else str(err)
    if not detail and isinstance(exc, (httpx.HTTPStatusError, httpx2.HTTPStatusError)):
        detail = exc.response.text
    detail = detail or getattr(exc, "message", None) or str(exc) or exc.__class__.__name__
    detail = mask_secrets(" ".join(str(detail).split()))
    return detail if len(detail) <= limit else detail[:limit] + "…"


def explain(
    exc: BaseException,
    *,
    provider: str,
    key_env: str,
    model: str | None = None,
    timeout_s: float | None = None,
    retries: int = 0,
) -> str:
    """Traduce una excepción de un proveedor a: qué falló, dónde y qué hacer."""
    if isinstance(exc, ToolError):
        return str(exc)
    status = status_of(exc)
    detail = short_detail(exc)
    tried = f" tras {retries} reintentos" if retries else ""
    target = f"'{model}'" if model else "este recurso"
    if status == 401:
        return f"401 en {provider}: clave rechazada. Revisa {key_env} en .env y reinicia el servidor (/mcp)."
    if status == 402:
        return f"402 en {provider}: saldo insuficiente. Recarga créditos en la cuenta de {provider}."
    if status == 403:
        return f"403 en {provider}: la clave no tiene acceso a {target}. Revisa el plan o los permisos de la cuenta."
    if status == 404:
        return (f"404 en {provider}: no existe {target}. Revisa el ID en config/providers.yaml "
                f"(list_providers muestra los configurados). Detalle: {detail}")
    if status == 429:
        return (f"429 en {provider}: límite de velocidad o cuota{tried}. "
                f"Espera un minuto o revisa el saldo. Detalle: {detail}")
    if status is not None and status >= 500:
        return f"{status} en {provider}: fallo del proveedor{tried}. Prueba más tarde u otro proveedor."
    if status is not None:
        return f"{status} en {provider}: petición rechazada. Revisa el modelo y los parámetros. Detalle: {detail}"
    if isinstance(exc, TIMEOUT_ERRORS):
        t = f" ({timeout_s:.0f} s)" if timeout_s else ""
        return (f"Timeout en {provider}{t}{tried}. Usa un prompt más corto u otro modelo, "
                f"o sube timeout_s en config/providers.yaml.")
    if isinstance(exc, NETWORK_ERRORS):
        return f"Sin conexión con {provider}{tried}: {detail}. Revisa la red, el proxy o la base_url."
    return f"Error inesperado en {provider} ({exc.__class__.__name__}): {detail}"


def format_error(exc: BaseException) -> str:
    """Texto final para el orquestador: siempre empieza por 'ERROR', nunca lleva traza."""
    if isinstance(exc, ToolError):
        return f"ERROR: {mask_secrets(str(exc))}"
    return f"ERROR inesperado ({exc.__class__.__name__}): {short_detail(exc)}"
