# Multiagentes y subagentes
id: multiagentes
resumen: Repartir el trabajo entre varios agentes especializados: agentes personalizados, subagentes y sistemas multiagente.

## Agentes personalizados
id: agentes-personalizados
resumen: Un agente con rol, instrucciones, herramientas y modelo propios, definido para un tipo de trabajo concreto.

- Se define por: rol y objetivo, instrucciones (system prompt), herramientas permitidas, modelo y límites (presupuesto, permisos).
- En Claude Code, el agente principal de cada proyecto lo definen su CLAUDE.md, sus comandos y sus skills; con el Agent SDK se programan agentes propios.
- Especializar mejora la calidad: un revisor que no ha escrito el código encuentra más fallos que el autor.

## Subagentes personalizados
id: subagentes
resumen: Agentes que el principal lanza para una subtarea; trabajan en su propia ventana de contexto y devuelven solo el resultado.

- En Claude Code: `.claude/agents/<nombre>.md` con cabecera `name`, `description` (cuándo usarlo), `tools` y `model`, y el prompt en el cuerpo.
- Ventaja clave: contexto aislado. El subagente lee 50 archivos y devuelve 20 líneas; la ventana del principal queda limpia → menos tokens y mejor foco.
- Úsalos para: explorar código, investigar, revisar críticamente (el "subagente crítico" de cada proyecto), tareas paralelas independientes.
- Evítalos para: cambios pequeños que el principal ya tiene en contexto (arrancar uno cuesta tokens: empieza en frío).
- Dales un modelo acorde: exploración y tareas mecánicas con el rápido; revisión crítica con el potente.

## Sistema multiagente
id: sistema-multiagente
resumen: Varios agentes coordinados (orquestador y trabajadores) para tareas grandes; potente pero multiplica el coste.

- Patrón orquestador-trabajadores: un agente planifica y reparte; los trabajadores ejecutan en paralelo; el orquestador integra y verifica.
- Otros patrones: cadena (salida de uno → entrada del siguiente), autor-revisor, votación entre varios.
- Coste: cada agente consume sus propios tokens; un sistema multiagente puede gastar varias veces lo que un agente solo. Úsalo cuando el trabajo es paralelizable o necesita perspectivas independientes.
- Claves: contratos claros entre agentes (salida estructurada con esquema JSON), estado compartido en archivos, un único responsable de fusionar, y puertas deterministas al final.
- Ejemplos propios: JARVIS (investigar → implementar → revisor independiente → puerta de fusión) y CARTERA-MULTIAGENTE (5 agentes).
