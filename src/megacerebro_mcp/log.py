"""Logging solo a stderr y a archivo rotatorio: stdout pertenece al protocolo MCP (stdio).

Toda línea pasa por mask_secrets() antes de escribirse, así que una clave nunca acaba en el log.
"""

import logging
import re
import sys
from collections.abc import Iterable
from logging.handlers import RotatingFileHandler
from pathlib import Path

FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

_known_secrets: list[str] = []
# Patrones típicos de clave aunque no estén en .env (p. ej. eco de un proveedor).
# El grupo 1 es el prefijo que se conserva; el resto se sustituye por ***.
_PATTERNS = [
    re.compile(r"\b((?:sk|xai|fal)-)[A-Za-z0-9_\-]{12,}"),
    re.compile(r"\b(AIza)[0-9A-Za-z_\-]{20,}"),
    re.compile(r"(?i)(authorization:\s*(?:bearer|key)\s+)\S+"),
    re.compile(r"(?i)([?&]key=)[^&\s]+"),
]


def register_secrets(values: Iterable[str]) -> None:
    for v in values:
        if v and len(v) >= 6 and v not in _known_secrets:
            _known_secrets.append(v)


def mask_secrets(text: str) -> str:
    for s in _known_secrets:
        text = text.replace(s, f"***{s[-4:]}" if len(s) > 12 else "***")
    for p in _PATTERNS:
        text = p.sub(r"\1***", text)
    return text


class MaskingFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return mask_secrets(super().format(record))


def setup_logging(log_file: Path, level: str = "INFO") -> None:
    root = logging.getLogger()
    root.setLevel(level)
    for h in list(root.handlers):
        root.removeHandler(h)

    # En Windows stderr usa cp1252 por defecto; Claude Code lo lee como UTF-8.
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    stderr = logging.StreamHandler(sys.stderr)
    stderr.setFormatter(MaskingFormatter(FORMAT))
    root.addHandler(stderr)

    try:
        log_file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fh = RotatingFileHandler(log_file, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(MaskingFormatter(FORMAT))
        root.addHandler(fh)
    except OSError as e:
        root.warning("No se pudo abrir el log %s: %s", log_file, e)

    # httpx registra cada petición a INFO; demasiado ruido.
    for noisy in ("httpx", "httpx2", "httpcore", "openai", "google_genai", "mcp"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
