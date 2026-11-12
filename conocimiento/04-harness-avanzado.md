# Harness avanzado
id: harness-avanzado
resumen: Extender el agente con comandos personalizados, Agent Skills y servidores MCP.

## Comandos personalizados
id: comandos
resumen: Prompts reutilizables que se lanzan con /nombre; convierten un procedimiento repetido en una orden.

- En Claude Code: un archivo markdown en `.claude/commands/<nombre>.md` (del proyecto) o `~/.claude/commands/` (personal). `/nombre args` lo ejecuta y `$ARGUMENTS` recibe los argumentos.
- Úsalos para rituales fijos: `/dia`, `/informe`, `/revisar <PROYECTO>`, `/coordinar` (los de JARVIS).
- Un buen comando lleva el prompt completo (rol, contexto, tarea, reglas y formato: ia/prompting) para no reescribirlo cada vez.
- Pueden limitar herramientas y elegir modelo en su cabecera (frontmatter).

## Agent Skills
id: skills
resumen: Paquetes de instrucciones, scripts y recursos que el agente carga solo cuando la tarea los necesita.

- Carpeta `.claude/skills/<nombre>/SKILL.md` con cabecera `name` y `description`, más archivos de apoyo (scripts, plantillas, referencias).
- Divulgación progresiva: al inicio solo se carga la descripción (pocos tokens); el cuerpo y los recursos entran cuando el agente decide usar la skill. Por eso ahorran contexto frente a meterlo todo en CLAUDE.md.
- La descripción decide cuándo se activa: di qué hace y cuándo usarla, con palabras que aparecerán en las peticiones.
- Diferencia con un comando: el comando lo lanzas tú; la skill la elige el agente (o tú con /nombre).

## Model Context Protocol (MCP)
id: mcp
resumen: Estándar abierto para conectar agentes con herramientas y datos externos mediante servidores.

- Arquitectura cliente-servidor: el cliente (Claude Code, otro agente) se conecta a servidores MCP que exponen herramientas (tools), recursos (datos) y prompts.
- Transportes: stdio (proceso local; nada puede escribir en stdout salvo el protocolo) y HTTP (servidor remoto).
- Alta en Claude Code: `claude mcp add <nombre> -- <comando>`; o en `.mcp.json` del proyecto.
- Buenas herramientas MCP: descripción que diga para qué sirve y cuándo NO usarla, errores en texto claro, respuestas cortas, sin bloqueos largos (job_id para lo lento).
- Coste: la definición de cada herramienta ocupa contexto en cada sesión; pocas herramientas bien descritas > muchas.
- Ejemplo propio: megacerebro-mcp (ask_model, analyze_documents, imágenes, y este cerebro: cerebro_indice/leer/buscar).
