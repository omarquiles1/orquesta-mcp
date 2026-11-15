# ECC: patrones de harness para Claude Code
id: ecc
resumen: Lo aprovechable de ECC (affaan-m/ECC, MIT): economía de tokens, modelo por tarea, memoria entre sesiones, aprendizaje continuo, verificación y subagentes.

## Qué es ECC y qué se tomó
id: ecc-origen
resumen: Repositorio de referencia de configuración de Claude Code y qué piezas usa ya el ecosistema de Omar.

ECC («Everything Claude Code», github.com/affaan-m/ECC, licencia MIT, ~300k estrellas en nov. 2026) es una colección de agentes, skills, comandos, hooks y reglas para Claude Code y otros harness. Guías clave: the-shortform-guide.md, the-longform-guide.md y the-security-guide.md.
Ya adoptado (15/11/2026):
- JARVIS `consumo.py` ← skill cost-tracking: una fila por llamada con tokens, caché, modelo, fase y coste.
- JARVIS `MODELOS` por fase ← comando model-route y skill cost-aware-llm-pipeline.
- JARVIS `lecciones.py` ← skill continuous-learning-v2 (instincts con confianza y ámbito).
- orquesta-mcp `gasto.py` y herramienta `consumo` ← cost-tracking + presupuesto con corte previo.
No adoptado (a propósito): instalar ECC entero (cientos de skills que se comen contexto), hooks que observan cada herramienta (latencia y ruido en la noche autónoma) y sus agentes por lenguaje que no usamos.

## Economía de tokens
id: ecc-tokens
resumen: Dónde se van los tokens y las palancas que más ahorran según ECC.

1. Medir primero: sin registro por llamada (entrada, salida, caché, modelo) no se sabe qué optimizar.
2. Modelo más barato suficiente: Haiku para buscar o editar algo simple, Sonnet para el 90 % del código, Opus solo para arquitectura, seguridad, depuración difícil o cuando el primer intento falló.
3. CLI + skill antes que MCP cuando el MCP solo envuelve una CLI (gh, supabase…): cada MCP cargado ocupa contexto.
4. Caché de prompt: lo fijo (reglas, guías) al principio y lo variable al final; un prefijo estable se cobra ~10 veces menos al releerse.
5. Código modular (archivos de cientos de líneas, no miles): se lee menos y sale bien a la primera.
6. Compactar a mano en límites lógicos (tras investigar, antes de implementar), no cuando el contexto revienta.
7. Lo que se repite se convierte en skill o lección: repetir el mismo descubrimiento es pagarlo dos veces.

## Elegir modelo por tarea
id: ecc-modelo
resumen: Tabla de ECC para enrutar cada tarea al modelo justo y cuándo escalar.

| Tarea | Modelo |
|---|---|
| Explorar, buscar archivos, documentar | Haiku |
| Implementación de varios archivos, revisión de PR | Sonnet |
| Arquitectura, seguridad, bugs complejos | Opus |
Escalar al siguiente modelo si el primer intento falla, si el cambio toca 5+ archivos o si es crítico de seguridad. En JARVIS la puerta de fusión (revisor) no se abarata sin decisión de Omar.

## Memoria entre sesiones
id: ecc-memoria
resumen: Guardar el estado de una sesión para retomarla sin reconstruir el contexto.

Al cerrar o antes de compactar, escribir un archivo de sesión con: qué funcionó (con evidencia), qué se probó y no funcionó, qué falta y en qué orden. Uno por sesión, para no arrastrar contexto viejo. ECC lo automatiza con hooks PreCompact, Stop y SessionStart; en JARVIS cumplen ese papel ideas/*.json, informes/ y ecosistema/registro/.

## Aprendizaje continuo
id: ecc-aprendizaje
resumen: Instincts de ECC: conocimiento atómico con confianza que se refuerza, se promociona y se olvida.

Una lección = disparador + acción + evidencia + confianza (0.3-0.9) + ámbito (proyecto o global). Sube con cada evidencia nueva, se promociona a global al verse en 2+ proyectos, se agrupa en skills cuando hay varias del mismo tema (/evolve) y decae si no se vuelve a ver. Al prompt solo van las de más confianza, con tope de caracteres (context-budget).

## Bucle de verificación
id: ecc-verificacion
resumen: Las seis comprobaciones de ECC antes de dar un cambio por bueno y la diferencia pass@k / pass^k.

Build → tipos → lint → tests con cobertura → búsqueda de secretos en el diff → revisión del diff (cambios no buscados, errores sin manejar, casos límite). Informe PASS/FAIL por fase y «listo / no listo para PR». Comprobar en local no es comprobar en el destino: si hace falta despliegue, se dice aparte.
pass@k = al menos uno de k intentos sale bien (para «que funcione»); pass^k = los k salen bien (para lo que debe ser fiable, como la puerta de fusión).

## Subagentes y recuperación iterativa
id: ecc-subagentes
resumen: Cómo delegar sin perder el propósito: fases con una entrada y una salida, y preguntas de vuelta al subagente.

- El subagente solo ve la consulta literal: pásale también el objetivo, no solo la pregunta.
- El orquestador evalúa cada respuesta y repregunta si no basta (máx. 3 ciclos).
- Fases encadenadas (investigar → planificar → implementar → revisar → verificar), cada una con una entrada y una salida en archivo; nunca saltarse fases.
- Paralelizar solo lo necesario, con worktrees y alcances que no se pisen.

## Investigar antes de programar
id: ecc-search-first
resumen: Buscar lo que ya existe (paquetes, MCP, skills, repos) antes de escribir código nuevo.

Antes de una utilidad nueva: ¿existe en el repo? ¿en PyPI/npm? ¿hay un MCP o skill? ¿un repo mantenido en GitHub? Decidir: adoptar tal cual (coincide, mantenido, MIT/Apache), extender con una capa fina, componer 2-3 piezas pequeñas o, solo si no hay nada, construir informado por lo encontrado.
