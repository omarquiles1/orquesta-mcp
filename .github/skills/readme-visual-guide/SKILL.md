---
name: README visual guide
description: Use when documenting Orquesta MCP behavior, setup, tools, async jobs, or contributor workflows.
---

# README visual guide

Keep the README scannable and factual:

- Lead with the user problem and the stdio boundary: short work returns directly; long work returns
  a persisted `job_id` for `job_status`.
- Use compact ASCII diagrams for request flow and contributor lanes. State that lanes are file
  ownership rules, not autonomous or continuously running agents.
- Describe only tools and configuration that exist in the repository. Explain the MCP client's
  orchestration role separately from the server's execution role.
- Keep install commands portable, explain document allow-lists and provider costs, and include
  troubleshooting plus known limitations.
- Do not claim unsupported Copilot skill compatibility; distinguish `.github/skills/` from the MCP
  registry in `skills/`.

For code or configuration changes, run `uv run ruff check` and `uv run pytest -q` using the
repository's offline test setup. Never make real provider calls or run `scripts/smoke_test.py`.
