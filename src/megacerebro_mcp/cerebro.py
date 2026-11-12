"""Cerebro: base de conocimiento local (pilares de la IA y guías de JARVIS) consultable a trozos.

Objetivo: que un agente gaste pocos tokens. Primero ve un índice de una línea por tema, luego lee
solo el tema que necesita o busca por palabras. Sin red, sin modelos y solo con la biblioteca
estándar, para que JARVIS pueda importarlo también fuera del servidor MCP.

Formato de cada `conocimiento/NN-*.md`:

    # Título del pilar
    id: pilar
    resumen: una línea

    ## Título del tema
    id: tema
    resumen: una línea

    cuerpo en markdown…
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

DIR_DEFECTO = Path(__file__).resolve().parents[2] / "conocimiento"

_PALABRAS_VACIAS = (
    "a al algo como con cual cuando de del el en es esta este esto la las lo los mas no o para pero por que "
    "se si sin sobre su sus un una uno y ya the of to and in is for"
)
_STOP = set(_PALABRAS_VACIAS.split())


class CerebroError(ValueError):
    """Error de formato o de consulta, con un mensaje pensado para el agente."""


@dataclass
class Tema:
    pilar: str
    id: str
    titulo: str
    resumen: str
    cuerpo: str

    @property
    def ref(self) -> str:
        return f"{self.pilar}/{self.id}"

    def texto(self) -> str:
        return f"## {self.titulo} [{self.ref}]\n{self.resumen}\n\n{self.cuerpo}".rstrip()


@dataclass
class Pilar:
    id: str
    titulo: str
    resumen: str
    temas: list[Tema] = field(default_factory=list)


def normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in sin_tildes if not unicodedata.combining(c))


def palabras(texto: str) -> list[str]:
    return [p for p in re.findall(r"[a-z0-9]+", normalizar(texto)) if len(p) > 1 and p not in _STOP]


def _cabecera(lineas: list[str], donde: str) -> tuple[str, str, int]:
    """Lee las líneas `id:` y `resumen:` que siguen a un título. Devuelve (id, resumen, usadas)."""
    datos: dict[str, str] = {}
    i = 0
    while i < len(lineas) and (not lineas[i].strip() or re.match(r"^(id|resumen):", lineas[i])):
        if lineas[i].strip():
            k, v = lineas[i].split(":", 1)
            datos[k] = v.strip()
        i += 1
    if not datos.get("id") or not datos.get("resumen"):
        raise CerebroError(f"{donde}: faltan las líneas 'id:' y 'resumen:' bajo el título")
    if not re.fullmatch(r"[a-z0-9-]+", datos["id"]):
        raise CerebroError(f"{donde}: id '{datos['id']}' inválido (solo a-z, 0-9 y guiones)")
    return datos["id"], datos["resumen"], i


def parsear(texto: str, origen: str = "?") -> Pilar:
    lineas = texto.splitlines()
    if not lineas or not lineas[0].startswith("# "):
        raise CerebroError(f"{origen}: la primera línea debe ser '# Título del pilar'")
    pid, presumen, usadas = _cabecera(lineas[1:], origen)
    pilar = Pilar(pid, lineas[0][2:].strip(), presumen)
    resto = lineas[1 + usadas:]
    inicios = [i for i, ln in enumerate(resto) if ln.startswith("## ")]
    if any(ln.strip() for ln in resto[: inicios[0] if inicios else len(resto)]):
        raise CerebroError(f"{origen}: hay texto entre la cabecera del pilar y el primer '## '")
    for n, ini in enumerate(inicios):
        fin = inicios[n + 1] if n + 1 < len(inicios) else len(resto)
        titulo = resto[ini][3:].strip()
        tid, tresumen, usadas = _cabecera(resto[ini + 1:fin], f"{origen} › {titulo}")
        cuerpo = "\n".join(resto[ini + 1 + usadas:fin]).strip()
        pilar.temas.append(Tema(pid, tid, titulo, tresumen, cuerpo))
    return pilar


class Cerebro:
    """Carga perezosa con recarga automática si cambia algún archivo."""

    def __init__(self, carpeta: Path = DIR_DEFECTO) -> None:
        self.carpeta = Path(carpeta)
        self._firma: tuple = ()
        self.pilares: list[Pilar] = []
        self._temas: dict[str, Tema] = {}
        self._indice_bm25: tuple[list[Counter], Counter, float] | None = None

    # ------------------------------------------------------------------ carga
    def _archivos(self) -> list[Path]:
        if not self.carpeta.is_dir():
            raise CerebroError(f"no existe la carpeta de conocimiento {self.carpeta}")
        return sorted(self.carpeta.glob("*.md"))

    def cargar(self) -> Cerebro:
        archivos = self._archivos()
        firma = tuple((a.name, a.stat().st_mtime_ns, a.stat().st_size) for a in archivos)
        if firma == self._firma:
            return self
        pilares = [parsear(a.read_text(encoding="utf-8"), a.name) for a in archivos]
        temas: dict[str, Tema] = {}
        ids_pilar: set[str] = set()
        for p in pilares:
            if p.id in ids_pilar:
                raise CerebroError(f"pilar repetido: '{p.id}'")
            ids_pilar.add(p.id)
            for t in p.temas:
                if t.ref in temas:
                    raise CerebroError(f"tema repetido: '{t.ref}'")
                temas[t.ref] = t
        self.pilares, self._temas, self._firma, self._indice_bm25 = pilares, temas, firma, None
        return self

    @property
    def temas(self) -> list[Tema]:
        return list(self.cargar()._temas.values())

    # ------------------------------------------------------------------ consultas
    def indice(self, con_resumen: bool = False) -> str:
        self.cargar()
        lineas = []
        for p in self.pilares:
            lineas.append(f"[{p.id}] {p.titulo} — {p.resumen}")
            if con_resumen:
                lineas += [f"  {t.ref}: {t.resumen}" for t in p.temas]
            else:
                lineas.append("  " + ", ".join(t.id for t in p.temas))
        return "\n".join(lineas)

    def resolver(self, ref: str) -> Tema | Pilar:
        """Acepta 'pilar/tema', 'tema', 'pilar' o el título; sin distinguir mayúsculas ni tildes."""
        self.cargar()
        clave = normalizar(ref.strip().strip("/"))
        if clave in self._temas:
            return self._temas[clave]
        for p in self.pilares:
            if clave in (p.id, normalizar(p.titulo)):
                return p
        candidatos = [t for t in self._temas.values() if clave in (t.id, normalizar(t.titulo))]
        if len(candidatos) == 1:
            return candidatos[0]
        if len(candidatos) > 1:
            raise CerebroError(f"'{ref}' es ambiguo: {', '.join(t.ref for t in candidatos)}")
        parecidos = [t.ref for t in self.buscar_temas(ref, 3)]
        pista = f" ¿Quizá {', '.join(parecidos)}?" if parecidos else " Usa cerebro_indice para ver los temas."
        raise CerebroError(f"no conozco el tema '{ref}'.{pista}")

    def leer(self, ref: str) -> str:
        x = self.resolver(ref)
        if isinstance(x, Tema):
            return x.texto()
        temas = "\n".join(f"- {t.ref}: {t.resumen}" for t in x.temas)
        return (f"# {x.titulo} [{x.id}]\n{x.resumen}\n\nTemas (lee uno con su referencia):\n{temas}")

    def _bm25(self) -> tuple[list[Counter], Counter, float]:
        if self._indice_bm25 is None:
            docs = []
            for t in self.temas:
                # El título, el id y el resumen pesan el triple que el cuerpo.
                cabeza = palabras(f"{t.titulo} {t.id.replace('-', ' ')} {t.resumen}")
                docs.append(Counter(cabeza * 3 + palabras(t.cuerpo)))
            df = Counter(p for d in docs for p in d)
            media = sum(sum(d.values()) for d in docs) / max(1, len(docs))
            self._indice_bm25 = (docs, df, media)
        return self._indice_bm25

    def buscar_temas(self, consulta: str, maximo: int = 3) -> list[Tema]:
        return [t for t, _ in self._puntuar(consulta)[:maximo]]

    def _puntuar(self, consulta: str) -> list[tuple[Tema, float]]:
        temas = self.temas
        docs, df, media = self._bm25()
        q = set(palabras(consulta))
        n, k1, b = len(docs), 1.4, 0.75
        res = []
        for t, d in zip(temas, docs, strict=True):
            largo = sum(d.values())
            s = 0.0
            for p in q:
                if p in d:
                    idf = math.log(1 + (n - df[p] + 0.5) / (df[p] + 0.5))
                    s += idf * d[p] * (k1 + 1) / (d[p] + k1 * (1 - b + b * largo / media))
            if s > 0:
                res.append((t, s))
        return sorted(res, key=lambda x: -x[1])

    def buscar(self, consulta: str, maximo: int = 3) -> str:
        if not palabras(consulta):
            raise CerebroError("la consulta no tiene palabras útiles")
        q = set(palabras(consulta))
        res = self._puntuar(consulta)[: max(1, min(maximo, 10))]
        if not res:
            return f"Sin resultados para '{consulta}'. Usa cerebro_indice para ver los temas."
        salida = []
        for t, s in res:
            lineas = [ln.strip() for ln in t.cuerpo.splitlines() if q & set(palabras(ln))]
            extracto = "\n".join(f"    {ln[:160]}" for ln in lineas[:2])
            cabeza = f"{t.ref} · {t.titulo} — {t.resumen} (puntuación {s:.1f})"
            salida.append(cabeza + (f"\n{extracto}" if extracto else ""))
        return "\n".join(salida) + "\n(Lee el tema completo con cerebro_leer('<pilar/tema>').)"
