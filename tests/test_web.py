"""Pilar web (conocimiento/09-web-apps.md) y skills web: coherencia de la especificación maestra."""

import json
import re

from megacerebro_mcp.cerebro import Cerebro
from megacerebro_mcp.settings import ROOT
from megacerebro_mcp.skills import Registro

PILAR = ROOT / "conocimiento" / "09-web-apps.md"


def temas():
    return {t.id: t for t in Cerebro(ROOT / "conocimiento").temas if t.pilar == "web"}


def test_owasp_2025_completo_a01_a10():
    ids = temas()
    for n in range(1, 11):
        assert f"owasp-a{n:02d}" in ids, f"falta A{n:02d}:2025"
    assert "Mishandling of Exceptional Conditions" in ids["owasp-a10"].titulo


def test_referencias_internas_existen():
    texto = PILAR.read_text(encoding="utf-8")
    assert set(re.findall(r"web/([a-z0-9-]+)", texto)) <= set(temas())


def test_temas_caben_en_una_lectura():
    assert all(len(t.cuerpo) < 4000 for t in temas().values())     # se inyectan por partes, nunca el pilar entero


def test_versiones_fijas_y_fechadas():
    v = temas()["versiones"].cuerpo
    assert "16/11/2026" in v and "16.4.6" in v and "18.7" in v and "0.8.7" in v
    assert not re.search(r"\^\d|~\d", v)                               # sin rangos


def test_skills_web_apuntan_a_temas_existentes_y_nacen_en_draft():
    ids, r = set(temas()), Registro(ROOT / "skills")
    web = [s for s in r.skills if s.id.startswith("web-")]
    assert len(web) >= 4 and r.errores == {}
    for s in web:
        assert s.estado == "draft"
        meta = json.loads((s.carpeta / "skill.json").read_text(encoding="utf-8"))
        assert {k.split("/", 1)[1] for k in meta["knowledge"]} <= ids
