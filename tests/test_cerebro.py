"""Cerebro: parser, consultas, recarga, herramientas MCP y uso desde fuera del servidor. Sin red."""

import subprocess
import sys
from pathlib import Path

import pytest

from megacerebro_mcp import server
from megacerebro_mcp.cerebro import Cerebro, CerebroError, parsear
from megacerebro_mcp.settings import ROOT, CerebroConfig, load_providers

PILAR = """# Pruebas
id: pruebas
resumen: Pilar de prueba.

## Escribir tests
id: tests
resumen: Cómo escribir un test que falle primero.

Un test de regresión fija el comportamiento. Usa pytest.

## Depurar
id: depurar
resumen: Encontrar la causa antes de tocar nada.

Reproduce el fallo, aísla la causa y escribe un test de regresión.
"""


@pytest.fixture
def carpeta(tmp_path: Path) -> Path:
    d = tmp_path / "conocimiento"
    d.mkdir()
    (d / "01-pruebas.md").write_text(PILAR, encoding="utf-8")
    return d


def test_parsear_lee_pilar_y_temas():
    p = parsear(PILAR, "x.md")
    assert (p.id, p.titulo, [t.ref for t in p.temas]) == ("pruebas", "Pruebas", ["pruebas/tests", "pruebas/depurar"])
    assert p.temas[0].cuerpo.startswith("Un test de regresión")


@pytest.mark.parametrize(("texto", "mensaje"), [
    ("Sin título\n", "primera línea"),
    ("# P\nresumen: r\n", "faltan las líneas"),
    ("# P\nid: Mal Id\nresumen: r\n", "inválido"),
    ("# P\nid: p\nresumen: r\n\ntexto suelto\n## T\nid: t\nresumen: r\n", "texto entre"),
])
def test_parsear_rechaza_formatos_rotos(texto, mensaje):
    with pytest.raises(CerebroError, match=mensaje):
        parsear(texto, "x.md")


def test_ids_repetidos_se_rechazan(carpeta):
    (carpeta / "02-otro.md").write_text(PILAR, encoding="utf-8")
    with pytest.raises(CerebroError, match="pilar repetido"):
        Cerebro(carpeta).cargar()


def test_leer_resolver_y_buscar(carpeta):
    c = Cerebro(carpeta)
    assert c.leer("pruebas/tests").startswith("## Escribir tests [pruebas/tests]")
    assert c.leer("DEPURAR").startswith("## Depurar")                         # id sin pilar ni mayúsculas
    assert "pruebas/depurar" in c.leer("pruebas")                             # pilar: lista de temas
    assert c.buscar_temas("causa del fallo")[0].ref == "pruebas/depurar"
    assert "Sin resultados" in c.buscar("kubernetes")
    with pytest.raises(CerebroError, match="¿Quizá pruebas/"):
        c.leer("regresion")
    with pytest.raises(CerebroError, match="palabras útiles"):
        c.buscar("de la")


def test_recarga_si_cambia_un_archivo(carpeta):
    c = Cerebro(carpeta)
    assert len(c.temas) == 2
    (carpeta / "02-mas.md").write_text("# Más\nid: mas\nresumen: r\n\n## Uno\nid: uno\nresumen: r\n\nx\n",
                                       encoding="utf-8")
    assert len(c.temas) == 3


def test_el_conocimiento_real_carga_y_tiene_las_guias_de_jarvis():
    c = Cerebro(ROOT / "conocimiento")
    refs = {t.ref for t in c.temas}
    assert {"guias/investigar", "guias/implementar", "guias/revisar"} <= refs   # JARVIS depende de ellas


async def test_herramientas_mcp(app, carpeta):
    app.cfg.cerebro = CerebroConfig(dir=carpeta, max_chars=60)
    indice = await server.cerebro_indice()
    assert indice.startswith("[pruebas] Pruebas") and "tests, depurar" in indice
    leido = await server.cerebro_leer("pruebas/tests")
    assert leido.endswith("[… recortado a 60 caracteres]")
    assert (await server.cerebro_buscar("depurar causa")).startswith("pruebas/depurar")
    error = await server.cerebro_leer("no-existe")
    assert error.startswith("ERROR: cerebro: no conozco el tema") and "Traceback" not in error


async def test_carpeta_inexistente_devuelve_error_sin_tumbar(app, tmp_path):
    app.cfg.cerebro = CerebroConfig(dir=tmp_path / "no-hay")
    assert (await server.cerebro_indice()).startswith("ERROR: cerebro: no existe la carpeta")


def test_config_por_defecto_y_rutas_relativas(tmp_path):
    assert CerebroConfig().dir == (ROOT / "conocimiento").resolve()
    cfg = load_providers(ROOT / "config" / "providers.yaml")
    assert cfg.cerebro.dir == (ROOT / "conocimiento").resolve()
    sin_seccion = tmp_path / "p.yaml"
    texto = (ROOT / "config" / "providers.yaml").read_text(encoding="utf-8").split("\ncerebro:")[0]
    sin_seccion.write_text(texto, encoding="utf-8")
    assert load_providers(sin_seccion).cerebro.max_chars == 12000             # yaml antiguo sigue valiendo


def test_cerebro_se_importa_sin_el_sdk_mcp():
    """JARVIS carga cerebro.py desde su propio venv, que no tiene mcp."""
    codigo = ("import sys; sys.modules['mcp'] = None; sys.path.insert(0, sys.argv[1]); "
              "import megacerebro_mcp.cerebro as c; print(len(c.Cerebro(sys.argv[2]).temas) > 0)")
    r = subprocess.run([sys.executable, "-c", codigo, str(ROOT / "src"), str(ROOT / "conocimiento")],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip() == "True"
