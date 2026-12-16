# Guías operativas para JARVIS
id: guias
resumen: Chuletas cortas para que JARVIS y sus agentes trabajen con menos tokens y menos errores.

## Ahorrar tokens
id: ahorro-tokens
resumen: Reglas para gastar menos contexto y dinero sin perder calidad.

1. Índice antes que contenido: cerebro_indice / ROADMAP / estado.json antes de abrir archivos.
2. Lee solo lo que necesitas: Grep y rangos de líneas en vez de archivos enteros; cerebro_leer de un tema, no del pilar.
3. Exploración amplia → subagente (devuelve conclusión, no volcados).
4. Modelo más barato que pueda hacerlo (ia/elegir-modelo); el potente solo para planificar y revisar.
5. Salida estructurada y corta (JSON con esquema, sin repetir la pregunta).
6. Estado en archivos (ideas/, informes/, BITACORA) para no reconstruirlo en cada sesión.
7. Presupuesto y tiempo máximos en cada llamada headless; parar a la primera señal de fallo de infraestructura (login caducado, sin red).

## Escribir el prompt de un agente
id: prompt-agente
resumen: Plantilla para los prompts que JARVIS da a sus agentes headless.

```
ROL: Eres JARVIS <implementando|investigando|revisando> en <PROYECTO>.
CONTEXTO: <carpeta/worktree>, <estado relevante>, <qué se probó ya>.
TAREA: <verbo + resultado comprobable>. Criterio de aceptación: <...>.
RESTRICCIONES: no commit/push; solo dentro de la carpeta; sin secretos; nada de refactors ajenos; presupuesto <X> USD.
FORMATO: JSON con el esquema dado (hecho, resumen, como_probar, pendiente).
```
Si la tarea resulta inviable, el agente debe decirlo (hecho=false) en vez de forzarla.

## Implementar una idea
id: implementar
resumen: Checklist de implementación segura en un proyecto de software.

1. Lee CLAUDE.md del proyecto y el código afectado. Imita su estilo.
2. Confirma que los tests pasan antes de tocar nada (línea base).
3. Traduce el criterio de aceptación a un test que falle.
4. Cambio mínimo que lo ponga en verde; nada fuera del alcance.
5. Toda la suite en verde (pytest; matlab -batch para test_*.m).
6. Antes de dar por hecho: repasa tu diff (`git diff`) buscando cambios no pedidos, secretos y errores tragados (ecc/ecc-verificacion).
7. Resumen honesto: qué se hizo, cómo probarlo, qué queda pendiente. Lo no comprobado se dice.
8. Si descubriste algo no obvio y reutilizable del proyecto, devuélvelo en `leccion` (disparador + acción).

## Revisar un diff
id: revisar
resumen: Qué mira el revisor independiente antes de aprobar una fusión.

- ¿Cumple el criterio de aceptación? ¿Hay un test que lo demuestre y que fallaría sin el cambio?
- Corrección: casos límite, unidades, errores silenciosos, datos sintéticos sin etiquetar.
- Alcance: ¿toca algo que no debía (secretos, CI, archivos ajenos)? ¿Es el cambio mínimo?
- Mantenibilidad: nombres, duplicación, coherencia con el estilo del proyecto.
- Errores silenciosos: `except` que se traga fallos, valores por defecto que ocultan datos que faltan.
- Nota 1-5; por debajo de 4 no se fusiona y se explica qué falta.
- Si ves una trampa que se repetirá en este proyecto, devuélvela en `leccion` (disparador + acción).

## Investigar un proyecto
id: investigar
resumen: Cómo proponer mejoras útiles y comprobables para un proyecto.

1. Entiende el proyecto: CLAUDE.md, README, agent_state (BITACORA, BACKLOG, HIPOTESIS), tests.
2. Busca sus puntos débiles reales (sin tests, sin validar, deuda, riesgos de negocio).
3. Inspírate en repos que hayas abierto de verdad (gh repo view), con licencia y actividad. Antes de proponer construir algo, busca si ya existe (paquete, MCP, skill): adoptar o extender antes que construir (ecc/ecc-search-first).
4. Propón 3-5 ideas como mini-specs (sdd/especificaciones): problema, propuesta, impacto y esfuerzo 1-5, criterio de aceptación verificable, primer paso.
5. Al menos dos ideas de esfuerzo ≤ 2. Si no hay tests, la primera idea es crearlos.
