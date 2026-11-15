---
name: Verificar con evidencia antes de dar algo por hecho
description: Las comprobaciones de ECC (tests, lint, tipos, build, secretos, diff) y cómo dejar evidencia citable.
version: 1.0.0
status: draft
requires: []
---

# Verificar con evidencia antes de dar algo por hecho

Antes de decir «hecho»:
1. Tests: el comando de test del proyecto, la suite entera. Anota el resumen («N passed»).
2. Lint, typecheck y build si el proyecto los declara (runtime.json). El lint es evidencia; los
   otros deciden.
3. Secretos: repasa tus líneas añadidas. Nada de claves, tokens ni rutas absolutas de tu equipo.
4. Diff: `git diff` completo. ¿Hay algo que no pedía la tarea? Quítalo.
5. Resume con evidencia citable: archivo:línea de lo que cambiaste y el comando con su resultado.
   Nunca «parece correcto». Lo no comprobado se dice.
Comprobar en local no es comprobar en el destino: si hace falta desplegar, dilo aparte.
