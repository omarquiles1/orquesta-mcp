"""`megacerebro-mcp --check`: diagnóstico local de la instalación. Sin red, sin coste y sin leer valores
de claves (solo si existen). Escribe en stderr: stdout queda reservado al protocolo MCP."""

import os
import stat
import sys
from pathlib import Path

from .settings import ConfigError, Settings, get_settings, load_providers


def run(settings: Settings | None = None, out=None) -> int:
    out = out or sys.stderr
    problems = 0

    def say(level: str, text: str) -> None:
        nonlocal problems
        problems += level == "ERROR"
        out.write(f"[{level}] {text}\n")

    s = settings or get_settings()
    say("OK" if sys.version_info >= (3, 12) else "ERROR", f"Python {sys.version.split()[0]} (se requiere 3.12+)")
    try:
        cfg = load_providers(s.providers_file)
    except ConfigError as e:
        say("ERROR", f"Configuración: {e}")
        return 1
    say("OK", f"Configuración válida: {s.providers_file}")

    env_file = Settings.model_config.get("env_file")
    if isinstance(env_file, Path) and env_file.is_file():
        mode = stat.S_IMODE(env_file.stat().st_mode)
        if os.name != "nt" and mode & 0o077:
            say("AVISO", f".env es legible por otros usuarios ({oct(mode)}): ejecuta chmod 600 {env_file.name}")
        else:
            say("OK", ".env con permisos privados")
    else:
        say("INFO", "No hay .env: solo funcionarán las herramientas gratuitas (o claves en variables de entorno)")

    keys = {p.api_key_env for p in cfg.providers.values()} | {cfg.documents.api_key_env, cfg.images.api_key_env}
    present = sorted(k for k in keys if s.key(k))
    missing = sorted(keys - set(present))
    say("OK" if present else "INFO", f"Claves presentes: {', '.join(present) or 'ninguna'}")
    if missing:
        say("INFO", f"Sin clave (esas herramientas devolverán un error claro): {', '.join(missing)}")

    for d in cfg.documents.allowed_dirs:
        if d.is_dir():
            say("OK", f"Carpeta de documentos permitida: {d}")
        else:
            say("AVISO", f"La carpeta permitida no existe: {d} (créala o cambia documents.allowed_dirs)")

    parent = next((p for p in [s.outputs_dir, *s.outputs_dir.parents] if p.exists()), None)
    if parent is not None and os.access(parent, os.W_OK):
        say("OK", f"Salidas en {s.outputs_dir}")
    else:
        say("ERROR", f"No se puede escribir en {s.outputs_dir} (define MEGACEREBRO_OUTPUTS_DIR)")

    if cfg.defaults.presupuesto_diario_usd is None:
        say("AVISO" if present else "INFO", "Sin tope diario: añade defaults.presupuesto_diario_usd en providers.yaml "
            "y un límite en la web de cada proveedor")
    else:
        say("OK", f"Tope diario estimado: {cfg.defaults.presupuesto_diario_usd:.2f} USD")

    out.write("Listo: sin errores.\n" if not problems else f"{problems} error(es): corrígelos antes de usarlo.\n")
    return 1 if problems else 0
