"""Arranca el servidor real por stdio, sin claves: debe arrancar igualmente y no ensuciar stdout."""

import os
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

KEYS = ("DEEPSEEK_API_KEY", "OPENAI_API_KEY", "XAI_API_KEY", "GEMINI_API_KEY", "FAL_KEY")
TOOLS = {"ask_model", "analyze_documents", "image_submit", "job_status", "list_jobs", "list_providers"}


async def test_stdio_handshake_without_keys(tmp_path: Path):
    env = {k: v for k, v in os.environ.items() if k not in KEYS}
    env.update({k: "" for k in KEYS})  # vacías: tienen prioridad sobre un .env real
    env.update({"MEGACEREBRO_LOG_FILE": str(tmp_path / "s.log"), "MEGACEREBRO_OUTPUTS_DIR": str(tmp_path)})
    params = StdioServerParameters(command=sys.executable, args=["-m", "megacerebro_mcp"], env=env)

    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = (await session.list_tools()).tools
        assert {t.name for t in tools} >= TOOLS
        assert all(t.description and "Cuándo" in t.description for t in tools if t.name != "list_jobs")
        by_name = {t.name: t for t in tools}
        for name in ("ask_model", "analyze_documents", "image_submit"):
            ann = by_name[name].annotations
            assert ann.open_world_hint is True and ann.read_only_hint is False and "pago" in by_name[name].title
        for name in ("list_providers", "consumo", "cerebro_buscar", "skills_leer"):
            assert by_name[name].annotations.read_only_hint is True
            assert by_name[name].annotations.open_world_hint is False

        res = await session.call_tool("ask_model", {"provider": "deepseek", "prompt": "x"})
        assert res.content[0].text.startswith("ERROR: Falta DEEPSEEK_API_KEY en .env")

        res = await session.call_tool("list_providers", {})
        assert "falta FAL_KEY" in res.content[0].text

    log = (tmp_path / "s.log").read_text(encoding="utf-8")
    assert "Configuración válida" in log and "Sin clave" in log
