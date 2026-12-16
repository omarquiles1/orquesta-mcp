"""Genera un boletin semanal con lanzamientos publicos de IA y MCP."""

from __future__ import annotations

import html
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

DIAS_VENTANA = 7
MAX_NOVEDADES = 8
TIMEOUT_S = 15


@dataclass(frozen=True)
class Fuente:
    repositorio: str
    area: str
    pregunta: str


FUENTES = (
    Fuente(
        "modelcontextprotocol/python-sdk",
        "Protocolo MCP",
        "¿Qué pruebas de interoperabilidad ayudarían a detectar cambios incompatibles del protocolo o del SDK?",
    ),
    Fuente(
        "modelcontextprotocol/servers",
        "Servidores MCP",
        "¿Qué patrones de herramientas MCP convendría evaluar para hacer más útil y predecible este servidor?",
    ),
    Fuente(
        "PrefectHQ/fastmcp",
        "Frameworks MCP",
        "¿Qué mejoras de ergonomía o rendimiento se pueden medir sin romper el contrato MCP existente?",
    ),
    Fuente(
        "openai/openai-python",
        "SDK de proveedores",
        "¿Qué cambios pueden afectar ask_model y cómo verificar compatibilidad sin gastar créditos?",
    ),
    Fuente(
        "anthropics/anthropic-sdk-python",
        "SDK de proveedores",
        "¿Qué cambios de cliente o API merece la pena cubrir con pruebas deterministas?",
    ),
    Fuente(
        "googleapis/python-genai",
        "SDK de proveedores",
        "¿Qué cambios de Gemini afectan el análisis de documentos y cómo probarlos con mocks?",
    ),
)


def _texto_markdown(valor: str) -> str:
    texto = re.sub(r"\s+", " ", valor).strip()
    texto = html.escape(texto, quote=False)
    return texto.replace("`", "\\`").replace("[", "\\[").replace("]", "\\]")


def _fecha(valor: str) -> datetime:
    fecha = datetime.fromisoformat(valor.replace("Z", "+00:00"))
    if fecha.tzinfo is None:
        raise ValueError("published_at no incluye zona horaria")
    return fecha.astimezone(UTC)


def recopilar_novedades(
    ahora: datetime, opener=None
) -> tuple[list[tuple[Fuente, dict[str, str]]], list[str]]:
    solicitar = opener or urlopen
    corte = ahora.astimezone(UTC) - timedelta(days=DIAS_VENTANA)
    novedades: list[tuple[Fuente, dict[str, str]]] = []
    errores: list[str] = []
    fuentes_correctas = 0

    for fuente in FUENTES:
        url = f"https://api.github.com/repos/{fuente.repositorio}/releases?per_page=5"
        cabeceras = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "orquesta-mcp-radar-ia",
        }
        token = os.environ.get("GITHUB_TOKEN")
        if token:
            cabeceras["Authorization"] = f"Bearer {token}"
        solicitud = Request(url, headers=cabeceras)

        try:
            with solicitar(solicitud, timeout=TIMEOUT_S) as respuesta:
                payload = json.loads(respuesta.read().decode("utf-8"))
        except HTTPError as exc:
            errores.append(f"{fuente.repositorio}: HTTP {exc.code}")
            continue
        except (URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            errores.append(f"{fuente.repositorio}: {type(exc).__name__}")
            continue

        if not isinstance(payload, list):
            errores.append(f"{fuente.repositorio}: respuesta de API no válida")
            continue
        fuentes_correctas += 1

        for release in payload:
            if not isinstance(release, dict) or release.get("draft") or release.get("prerelease"):
                continue
            publicada_raw = release.get("published_at")
            titulo_raw = release.get("name") or release.get("tag_name")
            enlace = release.get("html_url")
            if not all(isinstance(value, str) for value in (publicada_raw, titulo_raw, enlace)):
                errores.append(f"{fuente.repositorio}: lanzamiento con metadatos incompletos")
                continue
            try:
                publicada = _fecha(publicada_raw)
                parsed_url = urlparse(enlace)
            except ValueError:
                errores.append(f"{fuente.repositorio}: lanzamiento con metadatos incompletos")
                continue

            ruta_release = f"/{fuente.repositorio}/releases/"
            if (
                publicada < corte
                or parsed_url.scheme != "https"
                or parsed_url.netloc != "github.com"
                or not parsed_url.path.startswith(ruta_release)
            ):
                continue
            novedades.append(
                (
                    fuente,
                    {
                        "titulo": titulo_raw,
                        "fecha": publicada.strftime("%Y-%m-%d"),
                        "enlace": enlace,
                    },
                )
            )

    if fuentes_correctas == 0:
        detalle = ", ".join(errores) or "sin respuesta válida"
        raise RuntimeError(f"No se pudo consultar ninguna fuente: {detalle}")

    novedades.sort(key=lambda item: (item[1]["fecha"], item[0].repositorio), reverse=True)
    return novedades[:MAX_NOVEDADES], errores


def crear_boletin(
    ahora: datetime,
    novedades: list[tuple[Fuente, dict[str, str]]],
    errores: list[str],
) -> str:
    fin = ahora.astimezone(UTC).date()
    inicio = fin - timedelta(days=DIAS_VENTANA)
    lineas = [
        f"# Radar semanal de IA y MCP — {fin.isoformat()}",
        "",
        f"Ventana revisada: {inicio.isoformat()} a {fin.isoformat()} (UTC).",
        "",
        "Selección curada de lanzamientos públicos; no se copia código ni contenido de terceros.",
        "Las preguntas son hipótesis para investigar, no conclusiones ni tareas aprobadas.",
        "",
        "## Novedades",
        "",
    ]

    if novedades:
        for fuente, release in novedades:
            titulo = _texto_markdown(release["titulo"])
            repositorio = _texto_markdown(fuente.repositorio)
            lineas.extend(
                [
                    f"### [{titulo}]({release['enlace']})",
                    f"- Proyecto: [`{repositorio}`](https://github.com/{fuente.repositorio})",
                    f"- Publicado: {release['fecha']} · Área: {fuente.area}",
                    "- Relevancia para Orquesta: revisar el cambio frente a los proveedores, trabajos MCP y "
                    "pruebas actuales.",
                    f"- Pregunta de investigación: {fuente.pregunta}",
                    "",
                ]
            )
    else:
        lineas.extend(["No se encontraron lanzamientos nuevos en las fuentes consultadas.", ""])

    lineas.extend(
        [
            "## Fuentes",
            "",
            *[f"- [{fuente.repositorio}](https://github.com/{fuente.repositorio}/releases)" for fuente in FUENTES],
            "",
            "Solo se revisan hasta cinco lanzamientos recientes por repositorio y se muestran como máximo "
            "ocho novedades.",
            "Los cambios de código requieren una decisión y revisión humanas; este boletín no modifica el servidor.",
        ]
    )
    if errores:
        lineas.extend(
            [
                "",
                "## Fuentes no disponibles",
                "",
                *[f"- `{_texto_markdown(error)}`" for error in errores],
                "",
                "El boletín es parcial; estos errores no significan que no hubiera novedades.",
            ]
        )
    return "\n".join(lineas) + "\n"


def main() -> int:
    ahora = datetime.now(UTC)
    try:
        novedades, errores = recopilar_novedades(ahora)
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    destino = (
        Path(__file__).resolve().parents[1]
        / "docs"
        / "radar-ia"
        / f"boletin-{ahora.date().isoformat()}.md"
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(crear_boletin(ahora, novedades, errores), encoding="utf-8")
    print(f"Boletín generado: {destino}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
