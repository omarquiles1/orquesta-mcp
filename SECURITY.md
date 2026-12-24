# Security policy

## Reporting a vulnerability

Please **do not open a public issue** for security problems (for example, a way to leak provider keys,
bypass `documents.allowed_dirs`, or make the server send requests to an unexpected host).

Use GitHub's private reporting instead: **Security → Report a vulnerability** on this repository.
Include the affected version or commit, steps to reproduce, and the impact. Do not include real API
keys or personal data in the report.

## Scope

- The MCP server code in `src/`, its default configuration, and the CI workflow.
- Out of scope: the security of third-party providers (DeepSeek, OpenAI, xAI, Google, fal.ai) and of
  the MCP client that launches the server.

## If you leaked a key

Revoke it immediately in the provider's dashboard, create a new one, and update your local `.env`.
Removing it from Git history alone is not enough.
