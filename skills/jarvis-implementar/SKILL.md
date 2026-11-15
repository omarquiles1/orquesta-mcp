---
name: Implementar una idea
description: Checklist de implementación segura y mínima en un proyecto de Omar, con tests y resumen honesto.
version: 1.0.0
status: promoted
requires: [git]
---

# Implementar una idea

1. Lee CLAUDE.md del proyecto y el código afectado. Imita su estilo.
2. Confirma que los tests pasan antes de tocar nada (línea base).
3. Traduce el criterio de aceptación a un test que falle.
4. Cambio mínimo que lo ponga en verde; nada fuera del alcance.
5. Toda la suite en verde (pytest; matlab -batch para test_*.m).
6. Antes de dar por hecho: repasa tu diff (`git diff`) buscando cambios no pedidos, secretos y errores tragados (ecc/ecc-verificacion).
7. Resumen honesto: qué se hizo, cómo probarlo, qué queda pendiente. Lo no comprobado se dice.
8. Si descubriste algo no obvio y reutilizable del proyecto, devuélvelo en `leccion` (disparador + acción).
