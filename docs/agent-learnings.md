# Evidence-backed Learnings

Keep entries short. Record a reusable rule only when repository evidence supports it.

## 2026-12-16 — Resolve relative document permissions from the repository root

- **Observation:** The sample allow-list contained machine-specific home directories, and relative
  paths were resolved from the process working directory.
- **Cause:** `DocumentsConfig` called `Path.resolve()` without anchoring relative values to the
  repository.
- **Prevention:** Keep the sample allow-list at `./documents` and resolve relative configuration
  paths from `ROOT`.
- **Verification:** `test_yaml_has_no_secrets_and_expected_base_urls` changes cwd to a temporary
  directory and asserts the configured path still resolves under `ROOT`.
