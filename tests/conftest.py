"""Fixtures comunes. Ningún test toca la red: openai usa httpx2 (MockTransport) y fal usa httpx (respx)."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx2
import pytest

from megacerebro_mcp import server
from megacerebro_mcp.documents import DocumentAnalyzer
from megacerebro_mcp.images import FalClient
from megacerebro_mcp.jobs import JobStore
from megacerebro_mcp.log import register_secrets
from megacerebro_mcp.providers import LLMRouter
from megacerebro_mcp.settings import ROOT, ProvidersConfig, Settings, load_providers

DEEPSEEK_KEY = "sk-test-deepseek-0123456789abcdef"


class LLMMock:
    """Transporte falso para el SDK de openai. responses: (status, json) o excepción; el último se repite."""

    def __init__(self) -> None:
        self.responses: list[Any] = []
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if not self.responses:
            raise AssertionError(f"Petición LLM no esperada: {request.url}")
        r = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(r, Exception):
            raise r
        status, body = r
        return httpx2.Response(status, json=body)


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        deepseek_api_key=DEEPSEEK_KEY,
        openai_api_key="sk-test-openai-0123456789",
        xai_api_key=None,
        gemini_api_key="g-test",
        fal_key="fal-test",
        outputs_dir=tmp_path / "outputs",
        log_file=tmp_path / "test.log",
    )


@pytest.fixture
def allowed_dir(tmp_path: Path) -> Path:
    d = tmp_path / "permitida"
    d.mkdir()
    return d


@pytest.fixture
def cfg(allowed_dir: Path) -> ProvidersConfig:
    c = load_providers(ROOT / "config" / "providers.yaml")
    c.defaults.retry_base_s = 0.0
    c.defaults.tool_deadline_s = 2.0
    c.documents.allowed_dirs = [allowed_dir.resolve()]
    return c


@pytest.fixture
def llm() -> LLMMock:
    return LLMMock()


@pytest.fixture
def make_app(settings: Settings, cfg: ProvidersConfig, llm: LLMMock,
             monkeypatch: pytest.MonkeyPatch) -> Callable[[], server.App]:
    """Construye una App nueva (simula un arranque del servidor) y la instala en server.get_app."""

    def build() -> server.App:
        register_secrets(settings.secrets())
        a = server.App(
            settings=settings,
            cfg=cfg,
            router=LLMRouter(cfg, settings, http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(llm))),
            docs=DocumentAnalyzer(cfg, settings),
            fal=FalClient(cfg, settings),
            jobs=JobStore(settings.outputs_dir / "jobs.json"),
        )
        monkeypatch.setattr(server, "get_app", lambda: a)
        return a

    return build


@pytest.fixture
def app(make_app: Callable[[], server.App]) -> server.App:
    return make_app()
