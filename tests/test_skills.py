"""Registro de skills (fase 5 de JARVIS, 15/11/2026). Sin red."""

import asyncio
import json
import shutil
from pathlib import Path

import pytest

from megacerebro_mcp import server
from megacerebro_mcp.settings import ROOT
from megacerebro_mcp.skills import MAXIMO, Registro, SkillError, frontmatter

REALES = ROOT / "skills"


def crear(carpeta: Path, sid: str, status="validated", task_types=("implementar",), trigger="on_match",
          descripcion="Arreglar validación de entradas", cuerpo="Valida las entradas con tests.", bins=(),
          risk="routine", repos=("*",), languages=("*",), **cambios):
    d = carpeta / sid
    d.mkdir(parents=True)
    meta = {"id": sid, "name": sid.replace("-", " "), "version": "1.0.0", "status": status,
            "description": descripcion, "author": "t", "created": "2026-11-15", "changelog": [],
            "inputs": {}, "outputs": {}, "preconditions": ["p"], "postconditions": ["q"], "mcp_tools": [],
            "applies_to": {"repos": list(repos), "languages": list(languages), "task_types": list(task_types)},
            "risk_level": risk, "trigger": trigger, "acceptance_criteria": ["a"], "verification": ["pytest"],
            "requires": {"bins": list(bins)}, **cambios}
    (d / "skill.json").write_text(json.dumps(meta), encoding="utf-8")
    (d / "SKILL.md").write_text(f"---\nname: {meta['name']}\ndescription: {meta['description']}\nversion: "
                                f"{meta['version']}\nstatus: {meta['status']}\n---\n\n{cuerpo}\n", encoding="utf-8")
    return d


def ids(elegidas):
    return [s.id for s, _ in elegidas]


def test_las_skills_reales_son_validas_y_coherentes():
    r = Registro(REALES)
    assert r.errores == {} and len(r.skills) >= 6
    estados = {s.id: s.estado for s in r.skills}
    assert {estados[k] for k in ("jarvis-investigar", "jarvis-implementar", "jarvis-revisar")} == {"promoted"}
    for s in r.skills:
        assert s.meta["verification"] and s.meta["acceptance_criteria"] and s.meta["changelog"]
        assert "/Users/" not in s.cuerpo and "C:\\Users" not in s.cuerpo        # sin rutas de un equipo


def test_draft_y_deprecated_nunca_en_produccion(tmp_path):
    crear(tmp_path, "borrador", status="draft")
    crear(tmp_path, "vieja", status="deprecated")
    crear(tmp_path, "buena")
    r = Registro(tmp_path)
    assert ids(r.buscar("validación de entradas")[0]) == ["buena"]
    assert set(ids(r.buscar("validación de entradas", incluir_borradores=True)[0])) == {"buena", "borrador"}


def test_promoted_primero_y_como_mucho_cinco(tmp_path):
    for i in range(7):
        crear(tmp_path, f"s{i}", status="promoted" if i == 6 else "validated")
    elegidas, _ = Registro(tmp_path).buscar("validación de entradas", maximo=50)
    assert len(elegidas) == MAXIMO and ids(elegidas)[0] == "s6"


def test_irrelevantes_fuera_salvo_la_base_del_tipo_de_tarea(tmp_path):
    crear(tmp_path, "base", trigger="always", descripcion="Checklist general", cuerpo="Pasos generales.")
    crear(tmp_path, "otra", descripcion="Migraciones de bases de datos", cuerpo="Alembic.")
    r = Registro(tmp_path)
    assert ids(r.buscar("receta de paella", tipo_tarea="implementar")[0]) == ["base"]
    assert ids(r.buscar("receta de paella")[0]) == []                       # sin tipo: la base no entra
    assert "Ninguna skill relevante" in r.texto_busqueda("receta de paella")


def test_filtros_de_repo_lenguaje_tipo_y_riesgo(tmp_path):
    crear(tmp_path, "solo-js", languages=("javascript",))
    crear(tmp_path, "solo-orquesta", repos=("orquesta-mcp",))
    crear(tmp_path, "arriesgada", risk="high_risk")
    crear(tmp_path, "revisar", task_types=("revisar",))
    r = Registro(tmp_path)
    q = "validación de entradas"
    assert "solo-js" not in ids(r.buscar(q, lenguaje="python")[0])
    assert "solo-orquesta" not in ids(r.buscar(q, repo="jarvis")[0])
    assert "solo-orquesta" in ids(r.buscar(q, repo="ORQUESTA-MCP")[0])
    assert "revisar" not in ids(r.buscar(q, tipo_tarea="implementar")[0])
    elegidas, descartes = r.buscar(q, riesgo="routine")
    assert "arriesgada" not in ids(elegidas) and any("arriesgada: riesgo" in d for d in descartes)


def test_filtrado_por_entorno_binario_que_falta(tmp_path):
    crear(tmp_path, "necesita-algo", bins=("binario-que-no-existe-xyz",))
    crear(tmp_path, "necesita-python", bins=(Path(shutil.which("python3") or shutil.which("python")).name,))
    elegidas, descartes = Registro(tmp_path).buscar("validación de entradas")
    assert ids(elegidas) == ["necesita-python"]
    assert descartes == ["necesita-algo: falta en este equipo binario-que-no-existe-xyz"]


@pytest.mark.parametrize("cambio, error", [
    ({"status": "beta"}, "status"),
    ({"version": "1.0"}, "semver"),
    ({"risk_level": "medio"}, "risk_level"),
    ({"verification": []}, "verification"),
    ({"trigger": "a veces"}, "trigger"),
    ({"id": "otro-id"}, "distinto de la carpeta"),
])
def test_skill_invalida_no_se_carga(tmp_path, cambio, error):
    crear(tmp_path, "mala", **cambio)
    r = Registro(tmp_path)
    assert r.skills == [] and any(error in e for e in r.errores["mala"])
    assert "Skills inválidas" in r.texto_busqueda("x")


def test_skill_md_y_json_deben_coincidir(tmp_path):
    d = crear(tmp_path, "desfase")
    (d / "SKILL.md").write_text("---\nname: desfase\ndescription: otra\nversion: 2.0.0\nstatus: promoted\n---\nx",
                                encoding="utf-8")
    assert any("no coinciden" in e for e in Registro(tmp_path).errores["desfase"])


def test_frontmatter_con_listas():
    fm, cuerpo = frontmatter("---\nname: x\nrequires: [git, uv]\n---\n\n# Hola\n")
    assert fm == {"name": "x", "requires": ["git", "uv"]} and cuerpo.startswith("# Hola")


def test_leer_por_id_o_uri_con_contrato():
    r = Registro(REALES)
    texto = r.leer("skill://jarvis-implementar/1.0.0")
    assert texto.startswith("# Implementar una idea (skill://jarvis-implementar/1.0.0, promoted)")
    assert "Contrato:" in texto and "Verificación:" in texto
    with pytest.raises(SkillError):
        r.leer("no-existe")


async def test_herramientas_mcp(app):
    out = await server.skills_buscar("añadir tests a una validación", tipo_tarea="implementar")
    assert out.startswith("skill://jarvis-implementar/") and "draft" not in out
    assert (await server.skills_buscar("x", riesgo="enorme")).startswith("ERROR")
    assert (await server.skills_leer("jarvis-revisar")).startswith("# Revisar un diff")
    assert (await server.skills_leer("nada")).startswith("ERROR: no existe la skill")


def test_herramientas_registradas_en_el_servidor():
    nombres = {t.name for t in asyncio.run(server.mcp.list_tools())}
    assert {"skills_buscar", "skills_leer"} <= nombres and len(nombres) == 12
