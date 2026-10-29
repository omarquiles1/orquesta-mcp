import httpx2
import pytest

from megacerebro_mcp import server
from megacerebro_mcp.documents import DocumentAnalyzer
from megacerebro_mcp.images import FalClient
from megacerebro_mcp.jobs import JobStore
from megacerebro_mcp.providers import LLMRouter
from megacerebro_mcp.settings import ROOT, Settings, load_providers


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        deepseek_api_key="sk-test",
        openai_api_key="sk-test",
        xai_api_key=None,
        gemini_api_key="g-test",
        fal_key="fal-test",
        outputs_dir=tmp_path / "outputs",
        log_file=tmp_path / "test.log",
        retry_base_s=0.0,
        max_retries=2,
        tool_deadline_s=2.0,
    )


class LLMMock:
    """Transporte falso para el SDK de openai (usa httpx2, no httpx: respx no lo ve)."""

    def __init__(self):
        self.responses: list = []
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
def llm():
    return LLMMock()


@pytest.fixture
def app(settings, llm, monkeypatch):
    cfg = load_providers(ROOT / "config" / "providers.yaml")
    a = server.App(
        settings=settings,
        cfg=cfg,
        router=LLMRouter(cfg, settings, http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(llm))),
        docs=DocumentAnalyzer(cfg, settings),
        fal=FalClient(cfg, settings),
        jobs=JobStore(settings.outputs_dir / ".jobs.json"),
    )
    monkeypatch.setattr(server, "get_app", lambda: a)
    return a
