# Guía rápida (en español, sin tecnicismos)

Orquesta permite que **Claude Code pida ayuda a otros modelos de IA** (DeepSeek, OpenAI, xAI o Gemini),
que **Gemini lea documentos largos** y **generar imágenes**, sin salir de tu conversación con Claude.

## Antes de empezar

- Necesitas un ordenador con **Claude Code**, **Python 3.12** y **uv** instalados.
- Probarlo e instalarlo **es gratis**. Solo cuestan dinero las consultas a otros proveedores, y
  únicamente si pones tu propia clave de ese proveedor.

## Instalación (5 minutos)

En una terminal:

```sh
git clone https://github.com/omarquiles1/orquesta-mcp.git
cd orquesta-mcp
uv sync
uv run megacerebro-mcp --check
```

El último comando revisa la instalación **sin conectarse a nada ni gastar**. Si dice
`La carpeta permitida no existe`, crea la carpeta `documents` dentro de `orquesta-mcp`: ahí pondrás los
archivos que quieras que lea Gemini. Ninguna otra carpeta de tu ordenador es accesible.

Después, conéctalo a Claude Code (cambia la ruta por la de tu carpeta):

```sh
claude mcp add orquesta-mcp --scope user -- uv run --directory "/ruta/a/orquesta-mcp" megacerebro-mcp
```

Abre Claude Code, escribe `/mcp` y comprueba que aparece **orquesta-mcp**.

## Usarlo: pídeselo a Claude con tus palabras

| Quieres… | Escribe a Claude | ¿Cuesta? |
|---|---|---|
| Ver si está bien configurado | «Usa list_providers» | No |
| Ver qué documentos puede leer y cuánto costaría | «¿Qué documentos tengo?» (usa list_documentos) | No |
| Contrastar una decisión con varias IAs | «Contrasta con varias IAs si me conviene…» (usa contrastar) | Sí, una llamada por IA |
| Una segunda opinión | «Pregunta a deepseek con ask_model qué riesgos ve en este plan: …» | Sí |
| Resumir un PDF | «Usa analyze_documents con contrato.pdf y dime las fechas clave» | Sí |
| Una imagen | «Crea con image_submit una ilustración sencilla de…» y luego «mira el estado del trabajo» | Sí |
| Saber cuánto llevas gastado | «Usa consumo» | No |

## Recetas listas para el día a día

En Claude Code escribe `/` y busca **orquesta-mcp**: encontrarás recetas que guían todo el proceso y
siempre te preguntan antes de gastar.

| Receta | Para qué |
|---|---|
| `revisar_contrato` | Ver permanencias, penalizaciones, renovaciones y letra pequeña antes de firmar |
| `comparar_presupuestos` | Poner varios presupuestos en una tabla y elegir el mejor |
| `segunda_opinion` | Una respuesta contrastada con varias IAs en decisiones importantes |
| `resumir_documento` | Entender un documento largo en lenguaje sencillo |
| `redactar_respuesta` | Escribir un correo o mensaje (gratis) |
| `preparar_reclamacion` | Redactar una reclamación y saber los pasos (gratis) |

No sustituyen a un abogado, médico o asesor: te ayudan a preparar las preguntas correctas.

¿Quieres que el asistente vea menos herramientas? Arranca el servidor con
`MEGACEREBRO_HERRAMIENTAS=basico` y solo verá las de uso diario.

## Para no llevarte sustos con el gasto

1. Copia `.env.example` a `.env` y pon **solo** la clave del proveedor que vayas a usar.
2. En `config/providers.yaml`, quita el `#` de la línea `presupuesto_diario_usd` y pon tu límite diario
   (por ejemplo `1.0`). Orquesta reserva el coste máximo de cada llamada antes de hacerla y la rechaza
   si no cabe.
3. Pon también un **límite de gasto en la web de cada proveedor**: el de Orquesta es una estimación.

## Seguridad en tres frases

- Tus claves solo viven en `.env` (que nunca se sube a GitHub) y solo se envían a la web oficial de su
  proveedor.
- Gemini solo puede leer la carpeta `documents` (o las que tú añadas), y lo que le envíes sale de tu
  ordenador hacia Google.
- Si crees que una clave se ha filtrado, **revócala en la web del proveedor** y crea otra.

## Si algo falla

Ejecuta `uv run megacerebro-mcp --check` y sigue lo que diga. Los errores de las herramientas
empiezan por `ERROR:` y explican qué hacer (por ejemplo, qué clave falta).
