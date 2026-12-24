"""Recetas cotidianas (prompts), contraste entre IAs, lista de documentos y perfil básico. Sin red."""

import os
import sys
from pathlib import Path

import httpx2
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from megacerebro_mcp import recetas, server

KEYS = ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "XAI_API_KEY", "GEMINI_API_KEY", "FAL_KEY")


def completion(text: str, model: str) -> dict:
    return {"id": "x", "object": "chat.completion", "created": 0, "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10}}


async def test_contrastar_asks_each_provider_with_a_key(app, llm):
    def reply(request: httpx2.Request) -> httpx2.Response:
        host = request.url.host
        return httpx2.Response(200, json=completion(f"respuesta de {host}", "m"))
    llm.responses = []
    app.router._http_client = httpx2.AsyncClient(transport=httpx2.MockTransport(reply))
    app.router._clients.clear()

    out = await server.contrastar("¿Es buena idea?")

    # el fixture tiene clave para deepseek, openai y gemini (no xai)
    assert "## deepseek" in out and "## openai" in out and "## gemini" in out and "## xai" not in out
    assert "api.deepseek.com" in out and "Compara las respuestas" in out


async def test_contrastar_limits_and_errors(app, llm):
    out = await server.contrastar("x", ["deepseek", "openai", "gemini", "xai"])
    assert out.startswith("ERROR: Como mucho 3")
    app.settings.deepseek_api_key = app.settings.openai_api_key = app.settings.gemini_api_key = None
    assert (await server.contrastar("x")).startswith("ERROR: No hay ningún proveedor con clave")
    assert llm.requests == []


async def test_contrastar_respects_daily_cap_across_providers(app, llm):
    from megacerebro_mcp.server import _peor_caso
    precio = app.cfg.providers["deepseek"].pricing["deepseek-v4-pro"]
    app.cfg.defaults.presupuesto_diario_usd = _peor_caso(0, app.cfg.defaults.max_tokens, precio) * 1.2
    llm.responses = [(200, completion("ok", "deepseek-v4-pro"))]

    out = await server.contrastar("x", ["deepseek", "openai"])

    assert out.count("Presupuesto diario agotado") == 1 and len(llm.requests) == 1


async def test_list_documentos_shows_relative_names_and_costs(app, allowed_dir: Path):
    (allowed_dir / "facturas").mkdir()
    (allowed_dir / "facturas" / "luz.pdf").write_bytes(b"%PDF << /Type /Page >>")
    (allowed_dir / ".oculto.txt").write_text("x", encoding="utf-8")
    outside = allowed_dir.parent / "privado"
    outside.mkdir()
    (outside / "secreto.txt").write_text("x", encoding="utf-8")
    (allowed_dir / "enlace").symlink_to(outside, target_is_directory=True)

    out = await server.list_documentos()

    assert "facturas/luz.pdf" in out and "coste máx." in out and "application/pdf" in out
    assert "oculto" not in out and "secreto" not in out


async def test_list_documentos_missing_folder(app, allowed_dir: Path):
    app.cfg.documents.allowed_dirs = [allowed_dir / "falta"]
    assert "créala" in await server.list_documentos()


def test_recipes_ask_before_paying_and_mention_tools():
    texto = recetas.revisar_contrato("alquiler.pdf")
    assert "alquiler.pdf" in texto and "list_documentos" in texto and "confirmación" in texto
    assert "herramientas de pago" in recetas.redactar_respuesta("me cobraron dos veces")
    assert "contrastar" in recetas.segunda_opinion("¿Cambio de tarifa?")
    assert all(callable(fn) for _, fn in recetas.RECETAS.values())


def _params(tmp_path: Path, **extra: str) -> StdioServerParameters:
    env = {k: v for k, v in os.environ.items() if k not in KEYS}
    env.update(dict.fromkeys(KEYS, ""))
    env.update({"MEGACEREBRO_LOG_FILE": str(tmp_path / "s.log"), "MEGACEREBRO_OUTPUTS_DIR": str(tmp_path), **extra})
    return StdioServerParameters(command=sys.executable, args=["-m", "megacerebro_mcp"], env=env)


async def test_stdio_prompts_and_basic_profile(tmp_path: Path):
    async with stdio_client(_params(tmp_path, MEGACEREBRO_HERRAMIENTAS="basico")) as (r, w), \
            ClientSession(r, w) as session:
        await session.initialize()
        names = {t.name for t in (await session.list_tools()).tools}
        assert names == server.BASICO
        prompts = {p.name for p in (await session.list_prompts()).prompts}
        assert set(recetas.RECETAS) <= prompts
        msg = await session.get_prompt("comparar_presupuestos", {"archivos": "a.pdf, b.pdf"})
        assert "a.pdf, b.pdf" in msg.messages[0].content.text
