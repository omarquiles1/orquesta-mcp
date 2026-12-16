---
name: Autoskills from evidence
description: Use when a repeated repository failure or proven workflow may justify creating or refining a reusable skill.
---

# Autoskills from evidence

Create or update a skill only when there is concrete evidence of a recurring failure or a workflow
that will help future work in this repository. Record the observation, cause, prevention rule, and
verification in `docs/agent-learnings.md` first.

Use `.github/skills/<id>/SKILL.md` for Copilot CLI skills, with concise `name` and `description`
frontmatter. The separate `skills/<id>/` directory is an MCP registry with a `skill.json` contract;
do not claim that Copilot CLI discovers or interprets that registry.

Keep the skill scoped to one repeatable task. State its triggers, safe steps, and offline checks.
Do not encode secrets, personal paths, unverified assumptions, external-repository access, paid API
calls, or promises of scheduled/continuous execution. Verify repository changes with
`uv run ruff check` and `uv run pytest -q`; never run the live smoke test.
