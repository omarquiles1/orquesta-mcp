import asyncio
import json

import httpx2
import pytest
from conftest import DEEPSEEK_KEY

from megacerebro_mcp import server
from megacerebro_mcp.log import register_secrets
from megacerebro_mcp.settings import Provider


def completion(text: str, finish: str = "stop", model: str = "deepseek-v4-pro") -> dict:
    return {
        "id": "x",
        "object": "chat.completion",
        "created": 0,
        "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }


async def test_success_with_metadata(app, llm):
    llm.responses = [(200, completion("hola"))]
    out = await server.ask_model("deepseek", "di hola", system="eres breve")
    assert out.startswith("hola")
    assert "modelo: deepseek-v4-pro (deepseek)" in out
    assert "tokens: 12 entrada / 3 salida" in out and "latencia:" in out
    req = llm.requests[-1]
    assert str(req.url) == "https://api.deepseek.com/chat/completions"
    assert req.headers["authorization"] == f"Bearer {DEEPSEEK_KEY}"
    body = json.loads(req.read())
    assert body["messages"][0] == {"role": "system", "content": "eres breve"}
    assert body["max_tokens"] == app.cfg.defaults.max_tokens


async def test_openai_uses_max_completion_tokens(app, llm):
    llm.responses = [(200, completion("ok", model="gpt-6.1-sol"))]
    await server.ask_model("openai", "x")
    body = json.loads(llm.requests[-1].read())
    assert "max_completion_tokens" in body and "max_tokens" not in body


async def test_gemini_base_url_and_explicit_model(app, llm):
    llm.responses = [(200, completion("ok", model="gemini-4-carbon"))]
    out = await server.ask_model("gemini", "x", model="gemini-4-carbon")
    assert str(llm.requests[-1].url) == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
    assert "gemini-4-carbon (gemini)" in out


async def test_custom_openai_compatible_provider(app, llm):
    secret = "custom-test-secret-0123456789"
    app.cfg.providers["custom_gateway"] = Provider(
        base_url="https://models.example.invalid/v1",
        api_key_env="CUSTOM_LLM_API_KEY",
        default_model="verified-model-id",
        models=["verified-model-id"],
    )
    app.settings.provider_api_keys["custom_llm_api_key"] = secret
    register_secrets(app.settings.secrets())
    llm.responses = [(200, completion("custom answer", model="verified-model-id"))]

    out = await server.ask_model("custom_gateway", "hello")

    assert out.startswith("custom answer")
    assert str(llm.requests[-1].url) == "https://models.example.invalid/v1/chat/completions"
    assert llm.requests[-1].headers["authorization"] == f"Bearer {secret}"
    assert "custom_gateway [ok]" in await server.list_providers()


async def test_missing_key(app, llm):
    out = await server.ask_model("xai", "x")
    assert out == "ERROR: Falta XAI_API_KEY en .env (proveedor 'xai'). Añádela y reinicia el servidor (/mcp)."
    assert llm.requests == []


async def test_unknown_provider(app):
    out = await server.ask_model("mistral", "x")
    assert out.startswith("ERROR: Proveedor desconocido 'mistral'") and "deepseek" in out


async def test_429_retries_then_succeeds(app, llm):
    llm.responses = [(429, {"error": {"message": "slow down"}}), (200, completion("ok"))]
    assert (await server.ask_model("deepseek", "x")).startswith("ok")
    assert len(llm.requests) == 2


async def test_429_exhausted_max_3_retries(app, llm):
    llm.responses = [(429, {"error": {"message": "slow down"}})]
    out = await server.ask_model("deepseek", "x")
    assert out.startswith("ERROR: 429 en deepseek") and "tras 3 reintentos" in out
    assert len(llm.requests) == 4  # 1 intento + 3 reintentos


@pytest.mark.parametrize("status", [400, 401, 403])
async def test_client_errors_not_retried(app, llm, status):
    llm.responses = [(status, {"error": {"message": "nope"}})]
    out = await server.ask_model("deepseek", "x")
    assert out.startswith(f"ERROR: {status} en deepseek")
    assert len(llm.requests) == 1


async def test_401_message_is_actionable(app, llm):
    llm.responses = [(401, {"error": {"message": "bad key"}})]
    out = await server.ask_model("deepseek", "x")
    assert out == ("ERROR: 401 en deepseek: clave rechazada. "
                   "Revisa DEEPSEEK_API_KEY en .env y reinicia el servidor (/mcp).")


async def test_5xx_retried_until_exhausted(app, llm):
    llm.responses = [(503, {"error": {"message": "down"}})]
    out = await server.ask_model("deepseek", "x")
    assert out.startswith("ERROR: 503 en deepseek: fallo del proveedor tras 3 reintentos")
    assert len(llm.requests) == 4


async def test_timeout(app, llm):
    llm.responses = [httpx2.ReadTimeout("timed out")]
    out = await server.ask_model("deepseek", "x")
    assert out.startswith("ERROR: Timeout en deepseek (120 s) tras 3 reintentos")
    assert len(llm.requests) == 4


async def test_network_error(app, llm):
    llm.responses = [httpx2.ConnectError("boom")]
    assert (await server.ask_model("deepseek", "x")).startswith("ERROR: Sin conexión con deepseek")


async def test_key_never_appears_in_error(app, llm):
    llm.responses = [(400, {"error": {"message": f"invalid request, your key {DEEPSEEK_KEY} is weird"}})]
    out = await server.ask_model("deepseek", "x")
    assert DEEPSEEK_KEY not in out and "***" in out


async def test_truncation_notice(app, llm):
    llm.responses = [(200, completion("abc", finish="length"))]
    assert "truncada por max_tokens" in await server.ask_model("deepseek", "x")


async def test_slow_call_becomes_job_and_persists(app, monkeypatch):
    app.cfg.defaults.tool_deadline_s = 0.05

    class Slow:
        def render(self) -> str:
            return "respuesta lenta"

    async def slow(*_a, **_k):
        await asyncio.sleep(0.2)
        return Slow()

    monkeypatch.setattr(app.router, "ask", slow)
    out = await server.ask_model("deepseek", "x")
    assert out.startswith("PENDIENTE job_id=ask-")
    job_id = out.split("job_id=")[1].split()[0]

    assert (await server.job_status(job_id)).startswith("EN_CURSO")
    await asyncio.sleep(0.3)
    done = await server.job_status(job_id)
    assert done.startswith("COMPLETADO") and "respuesta lenta" in done
    saved = json.loads((app.settings.outputs_dir / "jobs.json").read_text(encoding="utf-8"))
    assert saved[0]["job_id"] == job_id and saved[0]["status"] == "COMPLETADO"


async def test_job_status_unknown(app):
    out = await server.job_status("nope")
    assert out.startswith("ERROR: job_id desconocido") and "list_jobs" in out
