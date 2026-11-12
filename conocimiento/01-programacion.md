# Fundamentos de programación
id: programacion
resumen: La base que la IA no sustituye: lógica, lenguajes, frameworks, datos, arquitectura, testing y depuración.

## Lógica
id: logica
resumen: Descomponer un problema en pasos, condiciones y bucles verificables antes de escribir código.

- Algoritmo = entrada → pasos finitos y deterministas → salida. Piensa primero en los casos: normal, límite (vacío, cero, máximo) y erróneo.
- Estructuras básicas: secuencia, decisión (if/match), repetición (for/while), funciones (una responsabilidad, nombre que diga qué hace).
- Complejidad: cuánto crece el coste con n. O(n²) sobre miles de elementos ya duele; busca diccionarios/índices antes que bucles anidados.
- Con IA: si no sabes explicar la lógica en 3-5 frases, el agente tampoco la acertará. Escríbela en la spec antes de pedir código.

## Lenguajes
id: lenguajes
resumen: Cada lenguaje tiene su terreno; elige por ecosistema y por quién lo mantendrá, no por moda.

- Python: datos, ciencia, IA, scripts y backends (FastAPI). Es el de casi todos los proyectos de Omar (venv por proyecto).
- JavaScript/TypeScript: web (front y Node). TypeScript añade tipos: menos errores que la IA cuela sin que se vean.
- MATLAB/Octave: cálculo numérico e ingeniería (ELUTRIACIÓN, DMST). SQL: consultar datos. Bash/PowerShell: automatizar.
- Tipado estático o anotaciones (type hints + ruff/mypy) = el agente recibe errores antes de ejecutar: bucle de corrección más barato.

## Frameworks
id: frameworks
resumen: Código ajeno que impone estructura; ahorra trabajo si lo eliges a propósito y lo fijas por versión.

- Librería: tú la llamas (numpy, httpx). Framework: él te llama a ti (FastAPI, React, pytest).
- Criterios: madurez y mantenimiento, documentación, licencia (MIT/BSD/Apache para copiar código), comunidad y que el modelo lo conozca bien.
- Fija versiones (uv.lock, requirements.txt, package-lock). La IA tiende a usar APIs antiguas: comprueba la versión instalada y su documentación oficial.

## Datos
id: datos
resumen: Formatos, validación y almacenamiento: los fallos de datos se propagan en silencio.

- Formatos: CSV (tabular simple), JSON (anidado), Parquet (grande, columnar), SQLite (base de datos en un archivo), YAML (configuración).
- Valida en la frontera: tipos, unidades, rangos y nulos al entrar (pydantic, esquemas). Nunca confíes en datos externos ni en la salida de un LLM sin validar.
- Etiqueta lo sintético como sintético. Separa datos de evaluación de los de ajuste (no se tocan umbrales mirando la semilla de evaluación).
- Secretos fuera del código y del repo (.env en .gitignore). Datos pesados fuera de git (en Omar: OneDrive\PROYECTOS\_DATOS).

## Arquitectura
id: arquitectura
resumen: Cómo se reparten las responsabilidades del sistema para que pueda crecer y cambiar sin romperse.

- Separa capas: entrada/interfaz, lógica de dominio (pura, testeable) y entrada/salida (red, disco, base de datos).
- Bajo acoplamiento, alta cohesión: cada módulo hace una cosa y conoce lo mínimo de los demás. Interfaces pequeñas y explícitas.
- Decide lo caro de cambiar al principio (datos, contratos, límites de seguridad) y deja lo barato para después.
- Documenta decisiones con su porqué (ADR corto o CLAUDE.md). Es el contexto que un agente necesita para no deshacerlas.
- Para diseñar arquitectura usa el modelo potente; para rellenarla, uno medio (ver ia/elegir-modelo).

## Testing
id: testing
resumen: Pruebas automáticas que demuestran que el código hace lo que dice; son la red de seguridad del trabajo con agentes.

- Pirámide: muchos unitarios (rápidos, sin red), algunos de integración, pocos end-to-end.
- Un test útil falla si el comportamiento se rompe. Escribe primero el que falla (rojo), luego el código (verde), luego limpia.
- Oráculos independientes: compara con otra librería o con un caso de libro (FATIGUETWIN contra FLife, SHM contra Lamb-Wave-Dispersion).
- Sin tests, un agente autónomo no puede demostrar nada: por eso la puerta de JARVIS exige tests en verde antes y después.
- Los tests no tocan la red ni gastan créditos (mocks, transportes falsos).

## Depuración
id: depuracion
resumen: Método para encontrar la causa de un fallo en vez de probar cambios al azar.

1. Reproduce el fallo con el caso mínimo (idealmente, un test que falla).
2. Lee el error completo: tipo, mensaje y la última línea del traceback que es tuya.
3. Formula una hipótesis y compruébala (print/log, depurador, aserción). Cambia una sola cosa cada vez.
4. Arregla la causa, no el síntoma; deja el test para que no vuelva.
- Bisección: `git bisect` o comentar la mitad del código para acotar dónde empieza.
- Con agentes: pásale el error exacto y el test que falla, no una descripción vaga. Si da dos vueltas sin avanzar, para y replantea.
