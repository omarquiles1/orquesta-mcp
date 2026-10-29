"""Un único cliente compatible con OpenAI, parametrizado por base_url."""

import logging

from openai import AsyncOpenAI

from .retry import ToolError, with_retries
from .settings import ProvidersConfig, Settings

log = logging.getLogger(__name__)


class LLMRouter:
    def __init__(self, cfg: ProvidersConfig, settings: Settings, http_client=None):
        self.cfg = cfg
        self.settings = settings
        self._http_client = http_client  # httpx2.AsyncClient opcional (tests: MockTransport)
        self._clients: dict[str, AsyncOpenAI] = {}

    def _client(self, name: str) -> AsyncOpenAI:
        p = self.cfg.providers.get(name)
        if p is None:
            raise ToolError(f"Proveedor desconocido '{name}'. Disponibles: {', '.join(self.cfg.providers)}")
        key = self.settings.key(p.api_key_env)
        if not key:
            raise ToolError(f"Falta {p.api_key_env} en .env para el proveedor '{name}'.")
        if name not in self._clients:
            self._clients[name] = AsyncOpenAI(
                api_key=key,
                base_url=p.base_url,
                timeout=self.settings.request_timeout_s,
                max_retries=0,  # los reintentos los gestiona with_retries
                http_client=self._http_client,
            )
        return self._clients[name]

    async def ask(self, provider: str, prompt: str, system: str | None = None, model: str | None = None) -> str:
        provider = provider.strip().lower()
        client = self._client(provider)
        model = model or self.cfg.providers[provider].default_model
        messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]

        resp = await with_retries(
            lambda: client.chat.completions.create(model=model, messages=messages),
            attempts=self.settings.max_retries + 1,
            base=self.settings.retry_base_s,
            what=f"{provider}/{model}",
        )
        if not resp.choices:
            raise ToolError(f"{provider}/{model} devolvió una respuesta sin contenido.")
        choice = resp.choices[0]
        text = choice.message.content or ""
        if resp.usage:
            log.info("%s/%s tokens in=%s out=%s", provider, model, resp.usage.prompt_tokens, resp.usage.completion_tokens)
        if choice.finish_reason == "length":
            text += "\n\n[AVISO: respuesta truncada por límite de tokens]"
        return text
