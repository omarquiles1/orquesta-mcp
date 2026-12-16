"""Pruebas del boletín de novedades de IA y MCP."""

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import URLError

import pytest

ESPEC = importlib.util.spec_from_file_location(
    "radar_ia",
    Path(__file__).resolve().parents[1] / "scripts" / "radar_ia.py",
)
assert ESPEC is not None and ESPEC.loader is not None
radar_ia = importlib.util.module_from_spec(ESPEC)
sys.modules[ESPEC.name] = radar_ia
ESPEC.loader.exec_module(radar_ia)


class Respuesta:
    def __init__(self, contenido: bytes):
        self.contenido = contenido

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self):
        return self.contenido


def lanzamiento(ahora: datetime, **cambios):
    return {
        "name": "Nueva versión [beta]",
        "tag_name": "v1.2.3",
        "html_url": "https://github.com/modelcontextprotocol/python-sdk/releases/tag/v1.2.3",
        "published_at": ahora.isoformat(),
        "draft": False,
        "prerelease": False,
        **cambios,
    }


def test_recopila_solo_lanzamientos_estables_de_la_ventana(monkeypatch):
    ahora = datetime(2026, 12, 16, tzinfo=UTC)
    fuente = radar_ia.FUENTES[0]
    monkeypatch.setattr(radar_ia, "FUENTES", (fuente,))
    payload = [
        lanzamiento(ahora),
        lanzamiento(ahora - timedelta(days=8), tag_name="v1.0"),
        lanzamiento(ahora, prerelease=True, tag_name="v2.0-rc"),
        lanzamiento(ahora, html_url="https://example.com/releases/v9"),
    ]

    novedades, errores = radar_ia.recopilar_novedades(
        ahora,
        opener=lambda *_args, **_kwargs: Respuesta(json.dumps(payload).encode()),
    )

    assert errores == []
    assert len(novedades) == 1
    assert novedades[0][1]["titulo"] == "Nueva versión [beta]"


def test_boletin_enlaza_fuente_y_propone_una_pregunta_de_investigacion():
    ahora = datetime(2026, 12, 16, tzinfo=UTC)
    fuente = radar_ia.FUENTES[0]
    release = {
        "titulo": "Nueva versión",
        "fecha": "2026-12-15",
        "enlace": "https://github.com/modelcontextprotocol/python-sdk/releases/tag/v1.2.3",
    }

    boletin = radar_ia.crear_boletin(ahora, [(fuente, release)], [])

    assert "[Nueva versión](https://github.com/modelcontextprotocol/python-sdk/releases/tag/v1.2.3)" in boletin
    assert "¿Qué pruebas de interoperabilidad" in boletin
    assert "no se copia código" in boletin


def test_falla_con_error_visible_si_todas_las_fuentes_fallan(monkeypatch):
    monkeypatch.setattr(radar_ia, "FUENTES", (radar_ia.FUENTES[0],))

    def fallar(*_args, **_kwargs):
        raise URLError("red no disponible")

    with pytest.raises(RuntimeError, match="No se pudo consultar ninguna fuente"):
        radar_ia.recopilar_novedades(datetime(2026, 12, 16, tzinfo=UTC), opener=fallar)
