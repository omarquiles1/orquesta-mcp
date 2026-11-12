# Harness engineering
id: harness
resumen: Todo lo que rodea al modelo para que trabaje bien: el agente, sus guardarraíles, el contexto que recibe y el plan que sigue.

## Agentes
id: agentes
resumen: Sistema que usa un modelo para cumplir un objetivo encadenando decisiones y acciones con herramientas, bajo supervisión.

Un agente usa un modelo para realizar tareas orientadas a un objetivo, encadenando decisiones y acciones. Puede, según los permisos y bajo supervisión:
planificar · consultar información · usar herramientas · modificar archivos · ejecutar código · comprobar resultados.

Bucle básico: objetivo → pensar/planificar → actuar (herramienta) → observar el resultado → ¿hecho? si no, repetir.
Modelo = cerebro; harness = cuerpo (herramientas, permisos, memoria, contexto). La calidad del agente depende tanto del harness como del modelo.
Ejemplo propio: JARVIS (autonomo.py) es un harness sobre Claude Code: investiga, implementa en worktree, prueba y un segundo agente revisa.

## Guardarraíles
id: guardarrailes
resumen: Límites que impiden que un agente haga daño: permisos, sandbox, hooks, presupuestos, puertas de calidad y revisión humana.

- Permisos: lista de herramientas permitidas y prohibidas (allow/deny). Mínimo privilegio: solo lo que la tarea necesita.
- Hooks: scripts que se ejecutan antes/después de cada herramienta y pueden bloquearla (en Omar: guard-iuta.ps1 protege la carpeta de la beca IUTA).
- Aislamiento: worktrees o ramas aparte, sandbox, sin acceso a secretos (.env).
- Presupuesto y tiempo: tope de USD y de minutos por llamada (--max-budget-usd, timeouts).
- Puertas deterministas: tests verdes antes y después, tamaño máximo del diff, archivos protegidos, revisor independiente con nota mínima. Nada irreversible sin humano (push forzado, borrar, enviar correos, dinero real).
- Reversibilidad: todo en git, fusiones deshacibles (autonomo.py deshacer).

## Contexto
id: contexto
resumen: Gestionar qué ve el modelo: lo justo y relevante, porque la ventana es limitada y el ruido empeora las respuestas.

- Context engineering: elegir qué entra en la ventana. Más no es mejor: el ruido diluye la atención y cuesta tokens.
- Capas: instrucciones persistentes (CLAUDE.md: reglas, comandos, decisiones), memoria entre sesiones, archivos que se leen bajo demanda y resultados de herramientas.
- Divulgación progresiva: primero un índice o resumen, luego solo la sección necesaria (así funciona este cerebro: cerebro_indice → cerebro_leer).
- Subagentes para explorar: leen mucho en su propia ventana y devuelven solo la conclusión.
- Conversaciones largas se compactan: deja el estado importante en archivos (BITACORA, ROADMAP), no solo en el chat.
- Lo que el código ya dice no hace falta repetirlo; lo que NO se deduce del código (porqués, prohibiciones) sí.

## Plan
id: plan
resumen: Pensar antes de actuar: dividir el objetivo en pasos verificables y acordarlo antes de tocar código.

- Modo plan: el agente investiga en solo lectura y propone un plan; se aprueba antes de editar.
- Un buen plan: objetivo, archivos afectados, pasos pequeños, riesgos y cómo se comprobará cada paso (criterio de aceptación).
- Lista de tareas (todo list) visible durante la ejecución: evita que el agente se pierda u olvide pasos.
- Replanificar cuando los hechos contradicen el plan, no forzarlo.
- El plan con el modelo potente; la ejecución, con el medio (ia/elegir-modelo).
