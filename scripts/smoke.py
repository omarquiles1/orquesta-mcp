"""Prueba de humo con claves REALES (gasta unos céntimos). Uso:

    uv run python scripts/smoke.py                 # todo lo que tenga clave
    uv run python scripts/smoke.py deepseek fal    # solo esos
    uv run python scripts/smoke.py docs ruta\a.pdf
"""

import asyncio
import sys
import time

from megacerebro_mcp import server
from megacerebro_mcp.log import setup_logging
from megacerebro_mcp.settings import get_settings


async def main(args: list[str]) -> int:
    s = get_settings()
    setup_logging(s.log_file, "INFO")
    app = server.get_app()
    wanted = set(args) or {*app.cfg.providers, "fal"}
    failures = 0

    async def wait_job(out: str) -> str:
        if "job_id=" not in out:
            return out
        job_id = out.split("job_id=")[1].split()[0]
        for _ in range(60):
            res = await server.job_status(job_id)
            if not res.startswith("EN_CURSO"):
                return res
            await asyncio.sleep(3)
        return f"ERROR timeout esperando {job_id}"

    for name, p in app.cfg.providers.items():
        if name not in wanted:
            continue
        if not s.key(p.api_key_env):
            print(f"[--] {name}: sin {p.api_key_env}, omitido")
            continue
        t = time.time()
        out = await wait_job(await server.ask_model(name, "Responde solo con la palabra: pong"))
        ok = not out.startswith(("ERROR", "FALLIDO"))
        failures += not ok
        print(f"[{'ok' if ok else 'XX'}] {name}/{p.default_model} ({time.time() - t:.1f}s): {out.strip()[:200]}")

    if "fal" in wanted and s.key("FAL_KEY"):
        out = await wait_job(await server.image_submit("a small red cube on a white table, studio light"))
        ok = out.startswith("COMPLETADO")
        failures += not ok
        print(f"[{'ok' if ok else 'XX'}] fal: {out}")

    if "docs" in wanted:
        paths = [a for a in args if a != "docs" and a not in app.cfg.providers and a != "fal"]
        out = await wait_job(await server.analyze_documents(paths, "Resume el documento en 3 líneas."))
        ok = not out.startswith(("ERROR", "FALLIDO"))
        failures += not ok
        print(f"[{'ok' if ok else 'XX'}] docs: {out.strip()[:500]}")

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
