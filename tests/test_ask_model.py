import asyncio
import json

import httpx2

from megacerebro_mcp import server


def completion(text, finish="stop"):
    return {
        "id": "x",
        "object": "chat.completion",
        "created": 0,
        "model": "deepseek-v4-pro",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
    }


async def test_ask_ok_with_system_and_default_model(app, llm):
    llm.responses = [(200, completion("hola"))]
    assert await server.ask_model("deepseek", "di hola", system="eres breve") == "hola"
    req = llm.requests[-1]
    assert str(req.url) == "https://api.deepseek.com/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-test"
    body = json.loads(req.read())
    assert body["model"] == "deepseek-v4-pro" and body["messages"][0]["role"] == "system"


async def test_base_url_per_provider(app, llm):
    llm.responses = [(200, completion("ok"))]
    await server.ask_model("gemini", "x", model="gemini-4-argon")
    assert str(llm.requests[-1].url) == "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"


async def test_retries_on_429_then_succeeds(app, llm):
    llm.responses = [(429, {"error": {"message": "slow down"}}), (200, completion("ok"))]
    assert await server.ask_model("deepseek", "x") == "ok"
    assert len(llm.requests) == 2


async def test_retries_on_5xx_until_exhausted(app, llm):
    llm.responses = [(503, {"error": {"message": "down"}})]
    out = await server.ask_model("deepseek", "x")
    assert out.startswith("ERROR") and "503" in out
    assert len(llm.requests) == app.settings.max_retries + 1


async def test_no_retry_on_400(app, llm):
    llm.responses = [(400, {"error": {"message": "bad"}})]
    out = await server.ask_model("deepseek", "x")
    assert out.startswith("ERROR") and "400" in out
    assert len(llm.requests) == 1


async def test_network_error_is_retried_and_reported(app, llm):
    llm.responses = [httpx2.ConnectError("boom")]
    assert (await server.ask_model("deepseek", "x")).startswith("ERROR")
    assert len(llm.requests) == app.settings.max_retries + 1


async def test_unknown_provider(app):
    out = await server.ask_model("mistral", "x")
    assert out.startswith("ERROR") and "deepseek" in out


async def test_missing_key(app):
    out = await server.ask_model("xai", "x")
    assert out.startswith("ERROR") and "XAI_API_KEY" in out


async def test_truncation_notice(app, llm):
    llm.responses = [(200, completion("abc", finish="length"))]
    assert "truncada" in await server.ask_model("deepseek", "x")


async def test_slow_call_returns_job_and_completes(app, monkeypatch):
    app.settings.tool_deadline_s = 0.05

    async def slow(*a, **k):
        await asyncio.sleep(0.2)
        return "respuesta lenta"

    monkeypatch.setattr(app.router, "ask", slow)
    out = await server.ask_model("deepseek", "x")
    assert out.startswith("PENDIENTE job_id=ask-")
    job_id = out.split("job_id=")[1].split()[0]

    assert (await server.job_status(job_id)).startswith("EN_CURSO")
    await asyncio.sleep(0.3)
    done = await server.job_status(job_id)
    assert done.startswith("COMPLETADO") and "respuesta lenta" in done


async def test_job_status_unknown(app):
    assert (await server.job_status("nope")).startswith("ERROR")
