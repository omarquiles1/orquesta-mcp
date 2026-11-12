# Spec-driven development
id: sdd
resumen: Desarrollo guiado por especificaciones: primero se escribe qué debe hacer el sistema y cómo se comprobará, después el agente lo construye.

## Especificaciones
id: especificaciones
resumen: Documento que describe el comportamiento esperado (qué y por qué), no la implementación; es el contrato con el agente.

- Una spec responde: problema, usuarios, comportamiento esperado, fuera de alcance, restricciones (técnicas, legales, de coste) y criterios de aceptación.
- Escribe el QUÉ y el PORQUÉ; el CÓMO va al diseño. Así la spec sobrevive a reescrituras.
- Corta y concreta: si no cabe en una página, divide la funcionalidad.
- Vive en el repo (versionada) y se actualiza cuando cambia el comportamiento: si no, miente al siguiente agente.
- Las ideas del roadmap de JARVIS son mini-specs: problema, propuesta, criterio de aceptación y primer paso.

## Taxonomía SDD
id: taxonomia-sdd
resumen: Tres niveles según el peso de la spec: spec-first, spec-anchored y spec-as-source.

| Nivel | Qué significa | Cuándo |
|---|---|---|
| Spec-first | Se escribe la spec antes de la tarea y guía al agente; después puede abandonarse | Tareas puntuales, funcionalidades pequeñas |
| Spec-anchored | La spec se mantiene tras la entrega y evoluciona con el código; es la referencia viva | Proyectos que se mantienen (lo recomendable para las startups) |
| Spec-as-source | La spec es la fuente principal; el código se regenera a partir de ella y no se edita a mano | Experimental; exige specs muy precisas |

Herramientas que lo aplican: GitHub Spec Kit, Kiro, Tessl (la clasificación es de un análisis de 2025 sobre estas herramientas; los términos aún no están cerrados).

## Estructura
id: estructura-sdd
resumen: Flujo en fases y archivos: principios del proyecto → requisitos → diseño → tareas → implementación verificada.

1. Principios (constitución): reglas que no se negocian del proyecto (en Claude Code, el CLAUDE.md).
2. Requisitos (`requirements.md` o `spec.md`): historias de usuario y criterios de aceptación.
3. Diseño (`design.md` o `plan.md`): arquitectura, modelos de datos, interfaces, decisiones y alternativas descartadas.
4. Tareas (`tasks.md`): pasos pequeños, ordenados, cada uno con su comprobación.
5. Implementación: una tarea cada vez, tests en verde, revisión, y se marca hecha.
Cada fase se revisa antes de pasar a la siguiente (humano en el bucle). Usa el modelo potente en 2-3 y el medio en 4-5.

## Criterios de aceptación
id: criterios-aceptacion
resumen: Condiciones verificables que dicen cuándo algo está terminado; idealmente se traducen directamente a tests.

- Formato Gherkin: DADO <contexto> CUANDO <acción> ENTONCES <resultado observable>.
- Formato EARS: "CUANDO <evento>, EL SISTEMA DEBE <respuesta>" (también: MIENTRAS <estado>, SI <condición no deseada>).
- Buenos criterios: observables, medibles (números, no "rápido"), independientes de la implementación, con casos límite y de error.
- Malo: "el informe es claro". Bueno: "CUANDO falta la columna caudal, EL SISTEMA DEBE abortar con un mensaje que nombre la columna y salir con código 2".
- Cada criterio → al menos un test. Si no se puede testear, reescríbelo.
