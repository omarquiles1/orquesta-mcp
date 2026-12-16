"""Registro de skills consultable. Solo biblioteca estándar.

JARVIS lo carga como archivo (como cerebro.py), así que no puede importar nada del paquete.

Cada skill es una carpeta `skills/<id>/` con:

* `SKILL.md`: frontmatter YAML (name, description, version, status, requires) y el cuerpo con las
  instrucciones. No se presupone que otros clientes entiendan todos estos campos.
* `skill.json`: el contrato. Entradas y salidas, precondiciones y postcondiciones, herramientas MCP,
  repos, lenguajes y tipos de tarea a los que aplica, riesgo, criterios de aceptación, verificación,
  requisitos de entorno, estado, versión, autor, fechas e historial.

Reglas del registro:
- Como mucho 5 por tarea y solo relevantes: o encajan con la consulta, o son la skill base del tipo
  de tarea (`trigger: always`).
- Nunca `deprecated`. `draft` solo en modo prueba, nunca en producción. `promoted` va primero.
- Si un requisito del entorno falta (un binario que no está en este equipo), la skill no se carga y
  se dice por qué. Es el filtrado por entorno de OpenClaw.
- Promoción y deprecación con evidencia: las métricas de uso las lleva el cliente. Cambiar el estado
  de una skill es un cambio en su `skill.json` que requiere revisión de mantenimiento.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

ESTADOS = ("draft", "validated", "promoted", "deprecated")
RIESGOS = ("trivial", "routine", "ambiguous", "high_risk")
PESO = {"promoted": 1.5, "validated": 1.0, "draft": 0.6}
MAXIMO = 5
ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
_STOP = {"de", "la", "el", "en", "y", "a", "los", "las", "del", "un", "una", "que", "por", "con", "para", "se",
         "es", "al", "lo", "su", "the", "of", "and", "to", "in", "for", "on", "is", "o", "no", "si", "como"}
CAMPOS = ("id", "name", "version", "status", "description", "author", "created", "changelog", "inputs", "outputs",
          "preconditions", "postconditions", "mcp_tools", "applies_to", "risk_level", "acceptance_criteria",
          "verification", "requires", "trigger")


class SkillError(ValueError):
    pass


def normalizar(texto: str) -> str:
    sin = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sin if not unicodedata.combining(c))


def palabras(texto: str) -> list[str]:
    return [p for p in re.findall(r"[a-z0-9]+", normalizar(texto)) if len(p) > 1 and p not in _STOP]


def frontmatter(texto: str) -> tuple[dict, str]:
    """Frontmatter YAML sencillo (clave: valor y listas [a, b]); sin dependencias."""
    if not texto.startswith("---"):
        return {}, texto
    partes = texto.split("\n---", 1)
    if len(partes) < 2:
        return {}, texto
    datos: dict = {}
    for linea in partes[0].splitlines()[1:]:
        if ":" not in linea or linea.lstrip().startswith("#"):
            continue
        k, v = linea.split(":", 1)
        v = v.strip().strip('"').strip("'")
        if v.startswith("[") and v.endswith("]"):
            datos[k.strip()] = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
        else:
            datos[k.strip()] = v
    return datos, partes[1].lstrip("-").lstrip("\n")


@dataclass
class Skill:
    id: str
    meta: dict
    cuerpo: str
    carpeta: Path
    faltan: list[str] = field(default_factory=list)       # requisitos de entorno que no están

    @property
    def estado(self) -> str:
        return self.meta["status"]

    @property
    def uri(self) -> str:
        return f"skill://{self.id}/{self.meta['version']}"


def validar(meta: dict, fm: dict, carpeta: str) -> list[str]:
    errores = [f"falta {c}" for c in CAMPOS if c not in meta]
    if errores:
        return errores
    if not ID.match(str(meta["id"])) or meta["id"] != carpeta:
        errores.append(f"id «{meta['id']}» inválido o distinto de la carpeta «{carpeta}»")
    if not SEMVER.match(str(meta["version"])):
        errores.append(f"version «{meta['version']}» no es semver")
    if meta["status"] not in ESTADOS:
        errores.append(f"status «{meta['status']}» no es {ESTADOS}")
    if meta["risk_level"] not in RIESGOS:
        errores.append(f"risk_level «{meta['risk_level']}» no es {RIESGOS}")
    if meta["trigger"] not in ("always", "on_match"):
        errores.append("trigger debe ser always u on_match")
    if not meta["verification"]:
        errores.append("verification vacía: toda skill dice cómo se comprueba")
    if not meta["acceptance_criteria"]:
        errores.append("acceptance_criteria vacío")
    for k in ("repos", "languages", "task_types"):
        if not isinstance((meta["applies_to"] or {}).get(k), list) or not meta["applies_to"][k]:
            errores.append(f"applies_to.{k} debe ser una lista no vacía ('*' = todos)")
    for k in ("name", "version", "status", "description"):
        if str(fm.get(k, "")) != str(meta[k]):
            errores.append(f"SKILL.md y skill.json no coinciden en {k}")
    texto = json.dumps(meta, ensure_ascii=False)
    if re.search(r"[A-Za-z]:\\\\Users|/Users/|/home/", texto):
        errores.append("rutas absolutas en skill.json")
    return errores


class Registro:
    def __init__(self, carpeta: Path) -> None:
        self.carpeta = Path(carpeta)
        self.skills: list[Skill] = []
        self.errores: dict[str, list[str]] = {}
        self._bm25: tuple[list[Counter], Counter, float] | None = None
        self.cargar()

    def cargar(self) -> Registro:
        self.skills, self.errores, self._bm25 = [], {}, None
        for d in sorted(p for p in self.carpeta.glob("*") if p.is_dir()):
            try:
                meta = json.loads((d / "skill.json").read_text(encoding="utf-8"))
                fm, cuerpo = frontmatter((d / "SKILL.md").read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                self.errores[d.name] = [f"no se puede leer: {e}"]
                continue
            errores = validar(meta, fm, d.name)
            if errores:
                self.errores[d.name] = errores
                continue
            bins = (meta.get("requires") or {}).get("bins") or []
            self.skills.append(Skill(meta["id"], meta, cuerpo, d, [b for b in bins if not shutil.which(b)]))
        return self

    def obtener(self, sid: str) -> Skill:
        s = next((s for s in self.skills if s.id == sid.strip().removeprefix("skill://").split("/")[0]), None)
        if s is None:
            raise SkillError(f"no existe la skill «{sid}». Disponibles: {', '.join(x.id for x in self.skills)}")
        return s

    def _indice(self) -> tuple[list[Counter], Counter, float]:
        if self._bm25 is None:
            docs = [Counter(palabras(f"{s.id.replace('-', ' ')} {s.meta['name']} {s.meta['description']}") * 3
                            + palabras(s.cuerpo)) for s in self.skills]
            df = Counter(p for d in docs for p in d)
            media = sum(sum(d.values()) for d in docs) / max(1, len(docs))
            self._bm25 = (docs, df, media)
        return self._bm25

    def buscar(self, consulta: str = "", repo: str | None = None, lenguaje: str | None = None,
               tipo_tarea: str | None = None, riesgo: str | None = None, maximo: int = MAXIMO,
               incluir_borradores: bool = False) -> tuple[list[tuple[Skill, float]], list[str]]:
        """(skills elegidas con su puntuación, descartes con motivo). Máximo 5, relevantes y del estado
        permitido; las de `trigger: always` para el tipo de tarea siempre entran (si cumplen el resto)."""
        docs, df, media = self._indice()
        q = set(palabras(consulta))
        n, k1, b = len(docs), 1.4, 0.75
        elegidas: list[tuple[Skill, float]] = []
        descartes: list[str] = []

        def encaja(lista: list[str], valor: str | None) -> bool:
            return valor is None or "*" in lista or normalizar(valor) in [normalizar(x) for x in lista]
        for s, d in zip(self.skills, docs, strict=True):
            ap = s.meta["applies_to"]
            if s.estado == "deprecated":
                continue
            if s.estado == "draft" and not incluir_borradores:
                continue
            if not (encaja(ap["repos"], repo) and encaja(ap["languages"], lenguaje)
                    and encaja(ap["task_types"], tipo_tarea)):
                continue
            if riesgo and RIESGOS.index(s.meta["risk_level"]) > RIESGOS.index(riesgo):
                descartes.append(f"{s.id}: riesgo {s.meta['risk_level']} mayor que el de la tarea ({riesgo})")
                continue
            if s.faltan:
                descartes.append(f"{s.id}: falta en este equipo {', '.join(s.faltan)}")
                continue
            largo = sum(d.values())
            puntos = sum(math.log(1 + (n - df[p] + 0.5) / (df[p] + 0.5)) * d[p] * (k1 + 1)
                         / (d[p] + k1 * (1 - b + b * largo / media)) for p in q if p in d)
            siempre = s.meta["trigger"] == "always" and tipo_tarea is not None
            if puntos <= 0 and not siempre:
                continue                                  # sin relación con la consulta: no se inyecta
            elegidas.append((s, (puntos + (10 if siempre else 0)) * PESO.get(s.estado, 1.0)))
        elegidas.sort(key=lambda x: -x[1])
        return elegidas[: max(1, min(int(maximo), MAXIMO))], descartes

    def texto_busqueda(self, *args, **kwargs) -> str:
        elegidas, descartes = self.buscar(*args, **kwargs)
        if not elegidas:
            lineas = ["Ninguna skill relevante para esta tarea. Dilo explícitamente si echas una en falta."]
        else:
            lineas = [f"{s.uri} [{s.estado}, riesgo {s.meta['risk_level']}] {s.meta['name']}: "
                      f"{s.meta['description']} (puntuación {p:.1f})" for s, p in elegidas]
            lineas.append("(Lee una con skills_leer('<id>').)")
        if descartes:
            lineas.append("Descartadas: " + "; ".join(descartes))
        if self.errores:
            lineas.append("Skills inválidas (no se cargan): "
                          + "; ".join(f"{k}: {v[0]}" for k, v in self.errores.items()))
        return "\n".join(lineas)

    def leer(self, sid: str) -> str:
        s = self.obtener(sid)
        m = s.meta
        contrato = (f"Contrato: entradas {json.dumps(m['inputs'], ensure_ascii=False)} · salidas "
                    f"{json.dumps(m['outputs'], ensure_ascii=False)}\nAntes: {'; '.join(m['preconditions'])}\n"
                    f"Después: {'; '.join(m['postconditions'])}\nAceptación: {'; '.join(m['acceptance_criteria'])}\n"
                    f"Verificación: {'; '.join(m['verification'])}")
        aviso = f"\n[AVISO: falta en este equipo {', '.join(s.faltan)}]" if s.faltan else ""
        cuerpo = s.cuerpo.strip()
        if cuerpo.startswith(f"# {m['name']}"):
            cuerpo = cuerpo[len(m["name"]) + 2:].lstrip()           # el título ya va en la cabecera
        return f"# {m['name']} ({s.uri}, {s.estado}){aviso}\n\n{cuerpo}\n\n---\n{contrato}"
