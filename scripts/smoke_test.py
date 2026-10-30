"""Prueba de humo con claves REALES: una llamada mínima por proveedor configurado.

Gasta unos céntimos. Es un script aparte del servidor, así que aquí print() sí está bien.

    uv run python scripts/smoke_test.py                     # LLMs + 1 imagen (si hay FAL_KEY)
    uv run python scripts/smoke_test.py --no-images         # solo LLMs
    uv run python scripts/smoke_test.py --doc C:\\ruta\\a.pdf  # añade analyze_documents
"""

import argparse
import asyncio
import sys
import time

from megacerebro_mcp import server
from megacerebro_mcp.log import setup_logging
from megacerebro_mcp.retry import ToolError
from megacerebro_mcp.settings import get_settings

PROMPT = "Responde exactamente con la palabra: OK"
Row = tuple[str, str, str, str, str, str]


async def smoke_llms(app: server.App) -> list[Row]:
    rows: list[Row] = []
    for name, p in app.cfg.providers.items():
        if not app.settings.key(p.api_key_env):
            rows.append((name, p.default_model, "SIN CLAVE", "-", "-", "-"))
            continue
        try:
            r = await app.router.ask(name, PROMPT)
            cost = r.cost_usd(p)
            rows.append((name, r.model, "OK" if r.text.strip() else "FALLO (respuesta vacía)",
                         f"{r.latency_s:.1f} s", f"{r.tokens_in}/{r.tokens_out}",
                         f"${cost:.6f}" if cost is not None else "?"))
        except ToolError as e:
            rows.append((name, p.default_model, f"FALLO: {e}", "-", "-", "-"))
    return rows


async def smoke_image(app: server.App) -> Row:
    fal, model = app.fal, app.cfg.images.default_model
    if not app.settings.key(app.cfg.images.api_key_env):
        return ("fal", model, "SIN CLAVE", "-", "-", "-")
    start = time.perf_counter()
    try:
        remote = await fal.submit("a small red cube on a white table, studio light", model)
        for _ in range(60):
            st = await fal.status(remote)
            if st.get("status") == "COMPLETED":
                if st.get("error"):
                    raise ToolError(str(st["error"]))
                result = await fal.result(remote)
                saved = await fal.download_images(result, app.settings.outputs_dir / "images", "smoke test cube")
                price = app.cfg.images.pricing.get(model)
                return ("fal", model, f"OK -> {saved[0].name}", f"{time.perf_counter() - start:.1f} s", "1 imagen",
                        f"${price:.4f}" if price is not None else "?")
            await asyncio.sleep(2)
        raise ToolError("sin terminar tras 120 s")
    except ToolError as e:
        return ("fal", model, f"FALLO: {e}", "-", "-", "-")


async def smoke_doc(app: server.App, path: str) -> Row:
    start = time.perf_counter()
    try:
        out = await app.docs.analyze([path], "Resume el documento en una frase.")
        tokens = out.rsplit("tokens: ", 1)[-1].split(" ·")[0]
        return ("gemini-docs", app.cfg.documents.model, "OK", f"{time.perf_counter() - start:.1f} s", tokens, "?")
    except ToolError as e:
        return ("gemini-docs", app.cfg.documents.model, f"FALLO: {e}", "-", "-", "-")


def print_table(rows: list[Row]) -> None:
    head: Row = ("Proveedor", "Modelo", "Resultado", "Latencia", "Tokens in/out", "Coste aprox.")
    cut = 70
    widths = [max(len(str(r[i])[:cut]) for r in [head, *rows]) for i in range(6)]
    for i, r in enumerate([head, *rows]):
        print(" | ".join(str(c)[:cut].ljust(w) for c, w in zip(r, widths, strict=True)))
        if i == 0:
            print("-+-".join("-" * w for w in widths))


async def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-images", action="store_true", help="no generar la imagen de prueba")
    ap.add_argument("--doc", help="ruta absoluta de un documento para probar analyze_documents")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    settings = get_settings()
    setup_logging(settings.log_file, "WARNING")
    app = server.get_app()

    rows = await smoke_llms(app)
    if not args.no_images:
        rows.append(await smoke_image(app))
    if args.doc:
        rows.append(await smoke_doc(app, args.doc))
    print_table(rows)

    failed = [r for r in rows if r[2].startswith("FALLO")]
    total = sum(float(r[5][1:]) for r in rows if r[5].startswith("$"))
    print(f"\n{len(rows) - len(failed)}/{len(rows)} sin fallo · coste total aprox. ${total:.4f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
