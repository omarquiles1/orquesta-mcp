"""Un único cliente compatible con OpenAI, parametrizado por base_url."""

import logging
import time
from dataclasses import dataclass
from typing import Any

from openai import AsyncOpenAI

from .retry import ToolError, explain, with_retries
from .settings import Provider, ProvidersConfig, Settings, check_key_destination

log = logging.getLogger(__name__)


@dataclass
class AskResult:
    provider: str
    model: str
    text: str
    tokens_in: int | None
    tokens_out: int | None
    latency_s: float
    truncated: bool = False
    requested_model: str | None = None

    def pricing_model(self, provider: Provider) -> str | None:
        if self.requested_model and self.model != self.requested_model:
            return self.requested_model if self.requested_model in provider.pricing else None
        if self.model in provider.pricing:
            return self.model
        if self.requested_model in provider.pricing:
            return self.requested_model
        return None

    def cost_usd(self, provider: Provider) -> float | None:
        price_model = self.pricing_model(provider)
        price = provider.pricing.get(price_model) if price_model else None
        if price is None or self.tokens_in is None or self.tokens_out is None:
            return None
        return (self.tokens_in * price.input + self.tokens_out * price.output) / 1_000_000

    def render(self) -> str:
        tin = "?" if self.tokens_in is None else self.tokens_in
        tout = "?" if self.tokens_out is None else self.tokens_out
        meta = (f"modelo: {self.model} ({self.provider}) · tokens: {tin} entrada / {tout} salida · "
                f"latencia: {self.latency_s:.1f} s")
        warn = "\n[AVISO: respuesta truncada por max_tokens]" if self.truncated else ""
        if self.requested_model and self.model != self.requested_model:
            warn += (f"\n[AVISO: se solicitó '{self.requested_model}' pero el proveedor informó "
                     f"'{self.model}'; revisa consumo para ver la tarifa usada.]")
        return f"{self.text}{warn}\n\n---\n{meta}"


class LLMRouter:
    def __init__(self, cfg: ProvidersConfig, settings: Settings, http_client: Any | None = None) -> None:
        self.cfg = cfg
        self.settings = settings
        self._http_client = http_client  # httpx2.AsyncClient opcional (tests: MockTransport)
        self._clients: dict[str, AsyncOpenAI] = {}

    def provider(self, name: str) -> Provider:
        p = self.cfg.providers.get(name)
        if p is None:
            raise ToolError(f"Proveedor desconocido '{name}'. Disponibles: {', '.join(self.cfg.providers)}.")
        return p

    def _client(self, name: str, p: Provider) -> AsyncOpenAI:
        key = self.settings.key(p.api_key_env)
        if not key:
            raise ToolError(f"Falta {p.api_key_env} en .env (proveedor '{name}'). "
                            "Añádela y reinicia el servidor (/mcp).")
        try:
            check_key_destination(p.api_key_env, p.base_url)
        except ValueError as e:
            raise ToolError(f"Proveedor '{name}': {e}. Revisa base_url en config/providers.yaml.") from e
        if name not in self._clients:
            self._clients[name] = AsyncOpenAI(
                api_key=key,
                base_url=p.base_url,
                timeout=p.timeout_s or self.cfg.defaults.timeout_s,
                max_retries=0,  # los reintentos los gestiona with_retries
                http_client=self._http_client,
            )
        return self._clients[name]

    async def ask(self, provider: str, prompt: str, system: str | None = None, model: str | None = None) -> AskResult:
        name = provider.strip().lower()
        p = self.provider(name)
        client = self._client(name, p)
        model = model or p.default_model
        d = self.cfg.defaults
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
        kwargs: dict[str, Any] = {p.max_tokens_param: p.max_tokens or d.max_tokens}

        start = time.perf_counter()
        try:
            resp = await with_retries(
                lambda: client.chat.completions.create(model=model, messages=messages, **kwargs),
                retries=d.max_retries,
                base=d.retry_base_s,
                what=f"{name}/{model}",
            )
        except Exception as e:
            raise ToolError(explain(e, provider=name, key_env=p.api_key_env, model=model,
                                    timeout_s=p.timeout_s or d.timeout_s, retries=d.max_retries)) from e
        latency = time.perf_counter() - start

        if not resp.choices:
            raise ToolError(f"{name}/{model} devolvió una respuesta sin contenido.")
        choice = resp.choices[0]
        usage = resp.usage
        result = AskResult(
            provider=name,
            model=resp.model or model,
            text=choice.message.content or "",
            tokens_in=usage.prompt_tokens if usage else None,
            tokens_out=usage.completion_tokens if usage else None,
            latency_s=latency,
            truncated=choice.finish_reason == "length",
            requested_model=model,
        )
        if result.model != model:
            log.warning("%s informó modelo %s para solicitud %s; el coste se estima con la tarifa solicitada",
                        name, result.model, model)
        log.info("%s/%s in=%s out=%s %.1fs", name, result.model, result.tokens_in, result.tokens_out, latency)
        return result
