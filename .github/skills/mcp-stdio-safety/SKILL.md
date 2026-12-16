---
name: MCP stdio safety
description: Use when changing or reviewing this repository's stdio server, provider integrations, document permissions, or related tests.
---

# MCP stdio safety

Keep the JSON-RPC stdio channel clean: never write diagnostics to stdout. Log only to stderr or files, and never expose secrets in logs or tool errors.

For code or configuration changes:

1. Keep provider tests offline with mocks or fake clients. Never run `scripts/smoke_test.py` or make real provider calls as part of routine checks.
2. Do not read or modify a real `.env` file. Keep credentials out of YAML, documentation, examples, and diffs.
3. Keep document access limited to configured `documents.allowed_dirs`; reject paths and symlinks that resolve outside them.
4. Run `uv run ruff check` and `uv run pytest -q`. The test suite checks that `src/` contains no `print(` calls.
5. Inspect `git diff --check`, `git status`, and the complete diff. Commit or push only when explicitly authorized.

Report which checks ran and distinguish mocked tests from any live integration test; do not imply that a real provider call was made.
