"""megacerebro-mcp.

`main` importa el servidor (y con él el SDK mcp) solo al llamarse: así `megacerebro_mcp.cerebro`
se puede importar desde otro entorno (JARVIS) sin tener instalado el SDK.
"""

__all__ = ["main"]


def main() -> None:
    from .server import main as _main

    _main()
