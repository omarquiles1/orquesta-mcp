"""Arranca el servidor real por stdio: si algo escribiera en stdout, el protocolo fallaría."""

import os
import sys

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def test_stdio_handshake_and_tools(tmp_path):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "megacerebro_mcp"],
        env={**os.environ, "MEGACEREBRO_LOG_FILE": str(tmp_path / "s.log"), "MEGACEREBRO_OUTPUTS_DIR": str(tmp_path)},
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        names = {t.name for t in (await session.list_tools()).tools}
        assert {"ask_model", "analyze_documents", "image_submit", "job_status", "list_providers"} <= names

        res = await session.call_tool("ask_model", {"provider": "inexistente", "prompt": "x"})
        assert res.content[0].text.startswith("ERROR")

        res = await session.call_tool("list_providers", {})
        assert "deepseek" in res.content[0].text
    assert "arrancando" in (tmp_path / "s.log").read_text(encoding="utf-8")
