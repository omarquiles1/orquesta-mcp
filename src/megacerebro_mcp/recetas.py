"""Recetas cotidianas expuestas como prompts MCP (en Claude Code aparecen como comandos /).

Pensadas para personas no técnicas: cada receta guía al asistente paso a paso, empieza por lo gratuito,
avisa y pide permiso antes de cualquier herramienta de pago, y recuerda cuándo hace falta un profesional.
"""

from typing import Any

REGLAS = (
    "Reglas: responde en el idioma del usuario y sin tecnicismos. Antes de usar una herramienta de pago "
    "(ask_model, contrastar, analyze_documents, image_submit) di qué vas a hacer, cuántas llamadas son y el "
    "coste aproximado (list_documentos lo estima para documentos; consumo muestra lo gastado) y espera su "
    "confirmación. Si el documento puede ser confidencial, recuerda que analizarlo lo envía a Google. "
    "No inventes datos: si algo no aparece, dilo."
)


def _receta(objetivo: str, pasos: list[str], entrega: str) -> str:
    numerados = "\n".join(f"{i}. {p}" for i, p in enumerate(pasos, 1))
    return f"{objetivo}\n\nPasos:\n{numerados}\n\nEntrega: {entrega}\n\n{REGLAS}"


def segunda_opinion(pregunta: str) -> str:
    return _receta(
        f"Quiero una respuesta fiable a esta pregunta: «{pregunta}».",
        [
            "Da primero tu propia respuesta, breve y con tu nivel de seguridad.",
            "Si la decisión tiene consecuencias (salud, dinero, legal, seguridad), propón contrastarla con "
            "`contrastar` (2 o 3 IAs) y pide permiso indicando el coste.",
            "Compara las respuestas: en qué coinciden, en qué discrepan y por qué puede ser.",
        ],
        "una conclusión clara, las discrepancias señaladas y qué verificar en una fuente oficial o con un "
        "profesional.",
    )


def revisar_contrato(archivo: str = "") -> str:
    cual = f"el contrato «{archivo}»" if archivo else "mi contrato (pregúntame cuál si no está claro)"
    return _receta(
        f"Revisa {cual} antes de que lo firme o lo renueve.",
        [
            "Usa `list_documentos` para localizar el archivo y ver el coste estimado.",
            "Con permiso, usa `analyze_documents` preguntando por: partes, objeto, precio total e impuestos, "
            "duración, renovación automática, permanencia y penalizaciones, cómo cancelar, plazos, garantías, "
            "datos personales y cláusulas inusuales o abusivas.",
            "Señala lo que falte o sea ambiguo.",
        ],
        "una tabla (apartado · qué dice · riesgo bajo/medio/alto) y una lista de preguntas para hacer antes "
        "de firmar. Aclara que no sustituye a un abogado.",
    )


def comparar_presupuestos(archivos: str = "") -> str:
    cuales = f"estos presupuestos: {archivos}" if archivos else "los presupuestos de mi carpeta de documentos"
    return _receta(
        f"Compara {cuales} para elegir el mejor.",
        [
            "Usa `list_documentos` para localizarlos y ver el coste estimado.",
            "Con permiso, analiza todos en una sola llamada de `analyze_documents` extrayendo: empresa, precio "
            "sin y con impuestos, qué incluye y qué no, plazos, forma de pago, garantía y validez de la oferta.",
            "Pon los importes en la misma base (con impuestos) antes de comparar.",
        ],
        "una tabla comparativa, la opción recomendada y por qué, y lo que conviene pedir o negociar a cada "
        "empresa.",
    )


def resumir_documento(archivo: str = "", para_quien: str = "una persona sin conocimientos técnicos") -> str:
    cual = f"«{archivo}»" if archivo else "el documento que te indique"
    return _receta(
        f"Resume {cual} para {para_quien}.",
        [
            "Si es un archivo pequeño de texto que puedes leer tú, hazlo sin coste; si es un PDF largo o "
            "escaneado, usa `list_documentos` y, con permiso, `analyze_documents`.",
            "Extrae la idea principal, los datos y fechas importantes y lo que exige hacer al lector.",
        ],
        "un resumen de 5 a 10 líneas en lenguaje sencillo, una lista de fechas o importes clave y las "
        "acciones pendientes.",
    )


def redactar_respuesta(situacion: str, tono: str = "educado y firme") -> str:
    return _receta(
        f"Ayúdame a escribir un mensaje o correo para esta situación: «{situacion}». Tono: {tono}.",
        [
            "Hazlo tú directamente: esta receta no necesita herramientas de pago.",
            "Si faltan datos imprescindibles (nombres, fechas, importes), pregúntalos o deja marcadores [así].",
        ],
        "un asunto, el texto listo para copiar y una versión más corta.",
    )


def preparar_reclamacion(problema: str) -> str:
    return _receta(
        f"Quiero reclamar por este problema: «{problema}».",
        [
            "Pregunta lo imprescindible: empresa, fechas, importe, qué se pidió ya y qué pruebas hay.",
            "Explica los pasos habituales (reclamar primero a la empresa por escrito y guardar justificante; "
            "si no responde, acudir a las vías de consumo de su país o región) indicando que debe comprobar "
            "plazos y requisitos en la web oficial correspondiente.",
            "Redacta la reclamación tú mismo, sin herramientas de pago.",
        ],
        "la reclamación lista para enviar, la lista de pruebas a adjuntar y los siguientes pasos con lo que "
        "hay que verificar en fuentes oficiales. Aclara que no es asesoramiento jurídico.",
    )


RECETAS: dict[str, tuple[str, Any]] = {
    "segunda_opinion": ("Segunda opinión fiable", segunda_opinion),
    "revisar_contrato": ("Revisar un contrato", revisar_contrato),
    "comparar_presupuestos": ("Comparar presupuestos", comparar_presupuestos),
    "resumir_documento": ("Resumir un documento", resumir_documento),
    "redactar_respuesta": ("Redactar un mensaje", redactar_respuesta),
    "preparar_reclamacion": ("Preparar una reclamación", preparar_reclamacion),
}


def registrar(mcp: Any) -> None:
    for nombre, (titulo, fn) in RECETAS.items():
        mcp.prompt(name=nombre, title=titulo, description=titulo)(fn)
