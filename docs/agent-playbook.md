# Daily Improvement Playbook

This is a manual workflow for a maintainer or coding assistant starting a work session. It does not
create scheduled jobs, autonomous agents, or a 24/7 service.

## Exclusive work lanes

| Lane | Owns | Guardrail |
|---|---|---|
| Core and reliability | `src/`, `config/` | Stdio, jobs, retries, document permissions, and runtime limits |
| Tests and quality | `tests/` | Offline tests with mocks/fakes, Ruff, and pytest |
| Visual documentation | `README.md`, `docs/` | Verified workflows, diagrams, tool descriptions, and user guidance |
| Autoskills | `.github/skills/` | Short Copilot CLI skills based on evidence; no invented integrations |

The root `skills/` directory is a separate MCP-exposed registry consumed by `skills_buscar` and
`skills_leer`. It requires `SKILL.md` plus `skill.json`; it is not a Copilot CLI discovery location.
Only change that registry when the MCP feature itself needs a skill entry.

One lane owns each file during a work cycle. Do not have concurrent agents edit the same file.
Cross-lane changes are serialized: agree on the behavior, let the owning lane edit its files, then
hand off the verified result to the next lane.

## Work cycle

1. **Observe:** Confirm the checkout is this repository, inspect `git status --short --branch`, and
   review available test failures or recent local history. Run `uv run ruff check` and
   `uv run pytest -q`; tests must use mocks and remain offline.
2. **Record evidence:** For a useful recurring pattern or failure, write down the symptom, cause,
   prevention rule, and verification in `docs/agent-learnings.md`. Do not turn a one-off preference
   or an unverified guess into a rule.
3. **Choose one lane:** Make the smallest change in the owning files. Do not inspect or modify other
   repositories. External patterns may be discussed conceptually only; do not copy code or claim
   observations that were not made.
4. **Create/refine a skill only when justified:** Use `.github/skills/<skill-id>/SKILL.md` for a
   Copilot CLI skill. Keep it focused, evidence-backed, and explicit about its checks and limits.
   The documented frontmatter is `name` and `description`; do not assume custom registry metadata is
   supported by Copilot CLI.
5. **Verify and inspect:** Run `uv run ruff check`, `uv run pytest -q`, and `git diff --check`.
   Review the full diff and scan for secrets, `.env` changes, and machine-specific paths. Never run
   `scripts/smoke_test.py` or call paid providers as part of this cycle.
6. **Publish deliberately:** Commit and push only when authorized. Never force-push or modify a
   different repository.

## Escalation and stopping

If work spans multiple lanes, hand it off sequentially rather than overlapping edits. If validation
fails, record the failure and fix it before publishing. If a fix depends on paid APIs, private data,
or another repository, stop that part and use mocks or a clearly stated limitation instead.
