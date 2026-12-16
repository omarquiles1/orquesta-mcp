#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Usage: %s [--dry-run] <docs|tests|autoskills|hygiene>\n' "${0##*/}" >&2
  exit 2
}

fail() {
  printf 'ERROR: %s\n' "$1" >&2
  exit 1
}

dry_run=0
if [[ "${1:-}" == "--dry-run" ]]; then
  dry_run=1
  shift
fi
[[ "$#" -eq 1 ]] || usage
lane="$1"

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
repo_root="$(cd "$script_dir/.." && pwd -P)"
cd "$repo_root"

git_root="$(git rev-parse --show-toplevel 2>/dev/null)" || fail "Run this script from a Git checkout."
[[ "$git_root" -ef "$repo_root" ]] || fail "The script must run from its own repository root."
[[ "$(git branch --show-current)" == "main" ]] || fail "This round only publishes from main."

origin_url="$(git remote get-url origin 2>/dev/null)" || fail "The origin remote is required."
case "$origin_url" in
  https://github.com/omarquiles1/orquesta-mcp|https://github.com/omarquiles1/orquesta-mcp.git|\
  git@github.com:omarquiles1/orquesta-mcp|git@github.com:omarquiles1/orquesta-mcp.git|\
  ssh://git@github.com/omarquiles1/orquesta-mcp|ssh://git@github.com/omarquiles1/orquesta-mcp.git)
    ;;
  *) fail "origin must point to omarquiles1/orquesta-mcp; remote value not shown." ;;
esac

git -c core.hooksPath=/dev/null fetch --quiet origin main || fail "Could not fetch origin/main."
git show-ref --verify --quiet refs/remotes/origin/main || fail "Fetch origin/main before starting a round."
[[ "$(git rev-parse HEAD)" == "$(git rev-parse origin/main)" ]] || fail "Local main must match origin/main."
[[ -z "$(git status --porcelain --untracked-files=all)" ]] || fail "Start from a clean worktree; existing changes are preserved."

for command_name in copilot uv python3; do
  command -v "$command_name" >/dev/null 2>&1 || fail "$command_name is required."
done

case "$lane" in
  docs)
    write_rules=(--allow-tool "write($repo_root/README.md)" --allow-tool "write($repo_root/docs/**)")
    write_rules+=(--deny-tool "write($repo_root/docs/ESTADO_ARQUITECTURA.pdf)")
    write_rules+=(--deny-tool "write($repo_root/docs/generar_pdf.ps1)")
    lane_scope="README.md and docs/"
    lane_goal="Improve one factual, user-facing documentation detail or diagram."
    ;;
  tests)
    write_rules=(--allow-tool "write($repo_root/tests/**)")
    lane_scope="tests/"
    lane_goal="Improve one focused unit test using mocks or fake clients; never add a live API test."
    ;;
  autoskills)
    write_rules=(--allow-tool "write($repo_root/.github/skills/**)")
    lane_scope=".github/skills/"
    lane_goal="Create or refine one short native skill only if docs/agent-learnings.md already contains supporting evidence."
    ;;
  hygiene)
    write_rules=(--allow-tool "write($repo_root/src/**)")
    lane_scope="src/"
    lane_goal="Make one low-risk, behavior-preserving code hygiene improvement."
    ;;
  *) usage ;;
esac

lock_dir="$(git rev-parse --git-path autonomous-round.lock)"
if ! mkdir "$lock_dir" 2>/dev/null; then
  fail "Another autonomous round is already running."
fi
trap 'rmdir "$lock_dir" 2>/dev/null || true' EXIT

mcp_names="$(
  copilot mcp list --json |
    python3 -c '
import json
import sys

config = json.load(sys.stdin)
servers = config.get("mcpServers")
if not isinstance(servers, dict):
    raise SystemExit("Unsupported `copilot mcp list --json` format; refusing to run.")
names = sorted(servers)
if any(not isinstance(name, str) or not name or "\n" in name or "\r" in name for name in names):
    raise SystemExit("Invalid MCP server name; refusing to run.")
print("\n".join(names))
'
)" || fail "Could not safely enumerate configured MCP servers."

copilot_args=(
  -p
  "Make exactly one small, evidence-backed improvement in the '$lane' lane: $lane_goal

Only edit files under $lane_scope. Do not edit or read real .env files, credentials, secrets, or files outside this repository. Do not change provider model IDs, prices, or limits. Do not use network, APIs, MCP tools, shell commands, or git. Do not stage, commit, or push. Do not modify this round runner or create scheduled/continuous automation. If there is no suitable improvement supported by repository evidence, make no changes and report why."
  --silent
  --disallow-temp-dir
  --deny-tool shell
  --deny-tool url
  --deny-tool memory
  --deny-tool 'read(.env)'
  --deny-tool 'read(.env.*)'
  --deny-tool 'read(**/*.pem)'
  --deny-tool 'read(**/*.key)'
  --deny-tool 'read(**/*.p12)'
  --deny-tool 'read(**/*.pfx)'
  --deny-tool 'read(**/credentials*)'
  --deny-tool 'read(**/secrets*)'
  --deny-tool 'write(.env)'
  --deny-tool 'write(.env.*)'
  --deny-tool 'write(**/*.pem)'
  --deny-tool 'write(**/*.key)'
  --deny-tool 'write(**/*.p12)'
  --deny-tool 'write(**/*.pfx)'
  --deny-tool 'write(**/credentials*)'
  --deny-tool 'write(**/secrets*)'
  --disable-builtin-mcps
)
copilot_args+=("${write_rules[@]}")
while IFS= read -r server_name; do
  [[ -n "$server_name" ]] && copilot_args+=(--disable-mcp-server "$server_name")
done <<< "$mcp_names"

if [[ "$dry_run" -eq 1 ]]; then
  printf 'Dry run: lane=%s; write scope=%s; configured MCP servers disabled=%s; no Copilot prompt, tests, commit, or push run.\n' \
    "$lane" "$lane_scope" "$(printf '%s\n' "$mcp_names" | grep -c . || true)"
  exit 0
fi

head_before="$(git rev-parse HEAD)"
if ! COPILOT_ALLOW_ALL=false copilot "${copilot_args[@]}"; then
  fail "Copilot round failed; no commit or push was attempted."
fi
[[ "$(git rev-parse HEAD)" == "$head_before" ]] || fail "The round changed Git history; stop for manual review."
git diff --cached --quiet || fail "The round staged files; stop for manual review."

path_allowed() {
  case "$lane:$1" in
    docs:docs/ESTADO_ARQUITECTURA.pdf|docs:docs/generar_pdf.ps1)
      return 1
      ;;
    docs:README.md|docs:docs/*|tests:tests/*|autoskills:.github/skills/*|hygiene:src/*)
      return 0
      ;;
    *)
      return 1
      ;;
  esac
}

check_changed_paths() {
  local record status path base
  while IFS= read -r -d '' record; do
    status="${record:0:2}"
    path="${record:3}"
    [[ "$status" == *R* || "$status" == *C* ]] && fail "Renames and copies require manual review."
    base="${path##*/}"
    case "$base" in
      .env|.env.*|.envrc|*.pem|*.key|*.p12|*.pfx|id_rsa*|credentials.*|secrets.*)
        fail "A protected environment or credential file changed; nothing will be committed."
        ;;
    esac
    path_allowed "$path" || fail "A file outside the selected lane changed; nothing will be committed."
  done < <(git status --porcelain=v1 -z --untracked-files=all)
}

secret_pattern='(sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{20,}|xai-[A-Za-z0-9_-]{20,}|fal-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|(OPENAI|DEEPSEEK|XAI|GEMINI|FAL)_API_KEY[[:space:]]*=[[:space:]]*[^[:space:]#]{10,}|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|/Users/[A-Za-z0-9._-]+|/home/[A-Za-z0-9._-]+|[A-Za-z]:\\Users\\[A-Za-z0-9._-]+|~[/]OneDrive)'

contains_sensitive_data() {
  sed \
    -e 's/223556219+Copilot@users.noreply.github.com/[copilot-coauthor]/g' \
    -e 's/git@github.com/[github-ssh-host]/g' |
    grep -Eiq "$secret_pattern"
}

check_secrets_in_diff() {
  if git diff --no-ext-diff --unified=0 | contains_sensitive_data; then
    fail "The diff may contain a secret, email, or machine-specific path; nothing will be committed."
  fi
  local path
  while IFS= read -r -d '' path; do
    if contains_sensitive_data < "$path"; then
      fail "A new file may contain a secret or machine-specific path; nothing will be committed."
    fi
  done < <(git ls-files --others --exclude-standard -z)
}

check_changed_paths
check_secrets_in_diff
git diff --check

if ! (uv run ruff check && uv run pytest -q); then
  fail "Ruff or pytest failed; changes remain local and no commit or push was made."
fi

check_changed_paths
check_secrets_in_diff
if [[ -z "$(git status --porcelain --untracked-files=all)" ]]; then
  printf 'No changes were made; checks passed, so there is nothing to commit or push.\n'
  exit 0
fi

case "$lane" in
  docs) git add -- README.md docs/ ;;
  tests) git add -- tests/ ;;
  autoskills) git add -- .github/skills/ ;;
  hygiene) git add -- src/ ;;
esac
git diff --cached --check
if git diff --cached --no-ext-diff --unified=0 | contains_sensitive_data; then
  fail "The staged diff may contain a secret or machine-specific path; no commit or push was made."
fi

git -c core.hooksPath=/dev/null commit \
  -m "chore: autonomous $lane round $(date +%Y-%m-%d)" \
  -m "Co-authored-by: Copilot <223556219+Copilot@users.noreply.github.com>"
GIT_TERMINAL_PROMPT=0 git -c core.hooksPath=/dev/null push origin main
git status --short --branch
