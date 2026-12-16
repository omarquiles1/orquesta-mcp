# Orquesta MCP

**Delegate model, document, and image work from Claude Code without turning the MCP server into another orchestrator.**
Orquesta uses stdio, returns short work directly, and persists longer jobs for later polling.
Provider access, document permissions, and optional daily spending limits are configured explicitly.

```text
Claude Code (sole orchestrator)
        |
        | MCP / JSON-RPC over stdio
        v
  Orquesta MCP <------------------- providers.yaml
        |                            models, limits, allowed_dirs
        +-- completes within 22 s --> result or actionable ERROR
        `-- exceeds the deadline ---> job_id ----> job_status
                                           |
                                           `-----> outputs/jobs.json
```

## What it is (and is not)

| Role | Responsibility |
|---|---|
| Claude Code, or another MCP client | Chooses tools, decides when to call them, and interprets results |
| Orquesta MCP | Executes the requested operation; it does not select models or make orchestration decisions |
| Configured provider | Performs model, document-analysis, or image-generation work |

This is **not** a multi-agent runtime. The `skills/` folder is an app-specific registry queried through MCP tools; it is not automatically discovered as Copilot CLI skills. This repository's native Copilot CLI skills live under `.github/skills/` (`mcp-stdio-safety`, `autoskills-from-evidence`, and `readme-visual-guide`). Copilot CLI documents `SKILL.md` discovery under `.github/skills/`, `.agents/skills/`, and `.claude/skills/`. Its documented frontmatter includes `name` and `description`; compatibility with this registry's additional `skill.json` contract is not assumed.

### Research and visual workflows (manual, not bundled integrations)

Voice, screen, mobile apps, search portals, and research databases are optional **user interfaces or
external harnesses**. The user or client moves the task and selected evidence between them; this
repository does not connect to them, monitor them, or verify citations automatically.

```text
 Voice / desktop / mobile / CLI
              |
              v
       User + supported client
          /             \
         /               \-- manual/official connector --> one research harness
        |                                                  (Consensus, Scholar,
        | MCP stdio                                       Perplexity, open index)
        v                                                        |
   Orquesta tool                                                  v
   | fast result OR job_id                                  source URL / DOI
   `-- job_status for long work                                  |
            \____________________________________________________/
                               |
                 check the original source
                               |
             [VERIFIED] / [INFERENCE] / [TO CONFIRM]
                               |
                 human-reviewed deliverable
```

The arrows across external tools are manual or depend on a client/vendor connector documented by its
maintainer; no connector is implied by this diagram. Orquesta remains a local MCP `stdio` server,
not a mobile endpoint. Skydive and voice/screen features are separate product interfaces whose
availability, permissions, and usage limits depend on the vendor. Never expose a local stdio process
through an improvised public tunnel or put account keys in prompts.

For non-technical, copy/paste flows see [manual recipe cards](docs/recipes.md). The
[harness-selection and source-verification guide](docs/research-harnesses.md) explains when to use
Consensus, Perplexity, Google Scholar, OpenAlex, arXiv, Crossref, or DOAJ—and when not to. These are
guides, not runtime features or a zero-cost guarantee; review current account terms before using an
external API.

## Contributor lanes

These are exclusive file-ownership lanes for a work cycle, **not autonomous agents**. One lane edits a file at a time; cross-lane work is handed off sequentially.

```text
Maintainer / coding assistant
            |
            +-- one owner per file
            |
            +--> Core       : src/, config/
            +--> Tests      : tests/
            +--> Docs       : README.md, docs/
            `--> Autoskills : .github/skills/
                     |
                     `-- serial handoff; never co-edit a file
                               |
                               v
                         Ruff + pytest
                               |
                   green + diff reviewed + authorized
                               v
                          commit / push
```

| Lane | Owns | Scope |
|---|---|---|
| Core and reliability | `src/`, `config/` | stdio, jobs, retries, document allow-lists, limits; `hygiene` allows behavior-preserving edits in `src/` |
| Tests and quality | `tests/` | Offline unit tests with mocks/fakes, Ruff, pytest |
| Visual documentation | `README.md`, `docs/` | Accurate diagrams, tool guidance, setup, and limitations |
| Autoskills | `.github/skills/` | Evidence-backed Copilot CLI skills; no invented compatibility |

The manual daily cycle and learning record are in [`docs/agent-playbook.md`](docs/agent-playbook.md) and [`docs/agent-learnings.md`](docs/agent-learnings.md). There is no scheduler or background agent: a maintainer or assistant runs the cycle when starting work. A reusable skill is added only for a demonstrated recurring failure or workflow.

```text
Observe repo -> record evidence -> implement in owning lane
                                      |
                                      v
                               recurring pattern?
                                 /       \
                               yes        no
                                |          |
                                v          |
                         refine skill      |
                                |          |
                                +-----+----+
                                      |
                                      v
                              Ruff + pytest
                                    |
                       reviewed diff + authorization
                                    |
                               commit / push
                                    |
                                    v
                                next session
                                    |
                                    `----> observe repo
```

### One guarded round

With Bash, Git, Python 3, `uv`, and Copilot CLI installed, run exactly one selected lane from a clean `main` checkout:

```sh
bash scripts/autonomous_round.sh docs
# or: tests | autoskills | hygiene
```

The runner makes one `copilot -p` call, scopes file writes to that lane, disables configured MCP servers and denies shell/URL tools. It never runs provider APIs or the live smoke test. Ruff and mocked pytest must both pass before it creates one commit and pushes to `origin/main`; failures leave changes local. Use `--dry-run <lane>` to check preconditions without a Copilot prompt. The runner is guarded by a Git lock and refuses dirty or out-of-date checkouts.

## Quickstart (under five minutes)

Requirements: Python 3.12+, [uv](https://docs.astral.sh/uv/), and Claude Code. This gets the
server installed and connected; provider keys are only needed for paid provider operations.

```sh
git clone https://github.com/omarquiles1/orquesta-mcp.git
cd orquesta-mcp
uv sync
cp .env.example .env
```

On Windows PowerShell, replace the copy command with:

```powershell
Copy-Item .env.example .env
```

Add only the provider keys for tools you intend to use to `.env`. The server starts without them; a tool requiring a missing key reports which variable to set. **Calls to external providers may incur charges on your provider account.** This project does not include provider credits. Tests use mocks and do not call provider APIs.

For a no-provider, no-charge check, run the offline suite:

```sh
uv run ruff check
uv run pytest -q
```

In Claude Code, `list_providers` checks the local configuration without making a provider request.

Review `config/providers.yaml` before connecting the server. In particular, `documents.allowed_dirs` defaults to `./documents` relative to the repository root; create that folder or set the list to directories you explicitly trust. Files outside those paths are rejected.

Register the server with Claude Code, replacing the placeholder with the absolute checkout path:

```sh
claude mcp add orquesta-mcp --scope user -- uv run --directory "/path/to/orquesta-mcp" megacerebro-mcp
```

PowerShell form:

```powershell
claude mcp add orquesta-mcp --scope user -- uv run --directory "C:\path\to\orquesta-mcp" megacerebro-mcp
```

The `megacerebro-mcp` executable and `MEGACEREBRO_*` environment prefix are retained for compatibility. The Claude Code server entry is named `orquesta-mcp`. Check registration with `claude mcp list`, then open `/mcp` in Claude Code.

## Tools

| Tool | Use it to… | Example request to Claude |
|---|---|---|
| `ask_model` | Ask a named configured provider for a second opinion | “Use `ask_model` with `deepseek` to critique this API design. Return risks and alternatives.” |
| `analyze_documents` | Ask Gemini about files inside `documents.allowed_dirs` | “Use `analyze_documents` on `report.pdf` in my allowed documents folder and extract the recommendations.” |
| `image_submit` | Submit an image prompt to the configured fal.ai queue | “Use `image_submit` to create a clean, flat illustration of a message queue.” |
| `job_status` | Check an asynchronous job or a request that exceeded the deadline | “Check the status of job `…`.” |
| `list_jobs` | Find recent jobs and recover a job ID | “Show my five most recent jobs.” |
| `list_providers` | See configured providers, models, missing keys, and limits | “Show the available providers and their configured defaults.” |
| `consumo` | Summarize recorded provider spending | “Summarize provider usage for the last 7 days.” |
| `skills_buscar` | Search the project's MCP-exposed skill registry | “Find a review checklist relevant to this Python change.” |
| `skills_leer` | Read a registry skill by ID | “Read the `jarvis-revisar` skill.” |
| `cerebro_indice` | List the local Markdown knowledge index | “Show the knowledge topics available in the server.” |
| `cerebro_leer` | Read one indexed knowledge reference | “Read the topic reference `…`.” |
| `cerebro_buscar` | Search the local knowledge base | “Search the knowledge base for retry guidance.” |

`ask_model` supports DeepSeek, OpenAI, xAI, and Gemini as configured; see `config/providers.yaml` and `list_providers` for the actual model IDs. The xAI integration returns a model response; it does not search X. `analyze_documents` uses Gemini's document API and only reads paths allowed by configuration.

### Short end-to-end demo

These are real provider operations, not part of the free test suite. Add the relevant provider keys
to `.env`, check your provider's billing, and put a document in an allowed directory before trying
the corresponding prompt:

```text
1. "Use ask_model with the deepseek provider to review this design: [paste a short design].
   Return the top three risks and one alternative."
2. "Use analyze_documents on documents/sample.pdf and summarize its recommendations."
3. "Use image_submit to create a simple blue-and-white illustration of a message queue.
   Then poll the returned job_id with job_status until it completes."
```

The document example requires `documents/` (or another configured allowed directory) and an
accessible `sample.pdf`. Image generation uses the configured fal.ai queue. `image_submit` and
long-running model/document requests return a `job_id`; poll with `job_status` rather than waiting
for a long tool call. All three provider operations may incur charges. By contrast,
`uv run pytest -q` uses mocks, and `list_providers` does not call a provider.

## Async jobs and state

```text
Tool call
   |
   +-- completes within tool_deadline_s --> response
   |
   `-- exceeds deadline ------------------> PENDIENTE job_id=...
                                               |
                                     persist outputs/jobs.json
                                               |
                           job_status(job_id) --> progress / result / error
```

The default tool deadline is 22 seconds (configurable). Longer model or document requests return a job ID; image generation is submitted to the provider queue and also returns a job ID. Job records are written atomically to `outputs/jobs.json`, so they survive a server restart. Generated images are saved under `outputs/images/`; tools return the path, not base64 data.

Example workflow:

1. Ask Claude to call `image_submit` or a long-running `ask_model` request.
2. Keep the returned `job_id`.
3. Ask Claude to call `job_status` with that ID; repeat while it reports `EN_CURSO`.
4. Use the completed result or returned image path.

## Configuration and cost

| File / setting | Controls |
|---|---|
| `.env` | Provider API keys; never commit this file |
| `config/providers.yaml` | Provider URLs/model IDs, timeouts, retries, document allow-list, image limits, and optional daily budget |
| `documents.allowed_dirs` | The only directories `analyze_documents` may read; links resolving outside are rejected |
| `defaults.tool_deadline_s` | Maximum time a tool waits before returning a job ID |
| `defaults.max_retries` | Retry ceiling for transient failures; configured failures are returned as actionable errors |
| `defaults.presupuesto_diario_usd` | Optional daily cap for `ask_model` and `analyze_documents`; unset means no cap |
| `outputs/jobs.json` | Persisted asynchronous job state |

Keep secrets out of YAML and source control. Configure only model IDs and prices that have been checked against the providers' official documentation. Provider API usage is billed separately by each provider; configure a daily cap if you want the server to reject paid calls above a threshold. Image-generation limits are configured separately.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Claude Code cannot start the server | Confirm `uv` is installed and the `--directory` value points to this checkout; inspect `/mcp` and `logs/orquesta-mcp.log` |
| A tool reports a missing API key | Add the named variable to `.env`, then restart the MCP server |
| `PENDIENTE job_id=…` | The request is still running; call `job_status` with that ID |
| `429` or a provider timeout | Check provider limits/status and the relevant timeout/retry settings; retry only if appropriate |
| A document path is rejected | Add its trusted parent directory to `documents.allowed_dirs` and restart the server |
| A model ID is rejected | Check `list_providers` and the provider's official model documentation, then update the YAML |
| `xai` does not search X | Expected: X search is not implemented |

## Development

```sh
uv sync
uv run ruff check
uv run pytest -q
```

The test suite uses mocks and does not make network or provider API calls. Do not use the optional live smoke test unless you explicitly intend to incur provider charges.

## Limitations and roadmap

- Provider availability, model IDs, pricing, and limits can change; the YAML is the configuration source of truth.
- The job store is a local JSON file, not a distributed queue.
- Image generation depends on the configured fal.ai queue; document analysis depends on Gemini.
- There is no automatic model selection, agent delegation, X search, or guaranteed completion time for provider-side jobs.
- Open work: expand provider-independent job observability and improve portable client setup docs. Any skill-format integration remains conditional on verified client compatibility.

When comparing future designs, require evidence rather than marketing claims: the existing offline
tests must remain provider-free, tools must respect the configured deadline and allowed directories,
persisted job state must remain inspectable after restart, and stdout must remain reserved for the stdio protocol. The
repository does not currently publish comparative benchmarks or claim superiority on throughput.

## Release

[`CHANGELOG.md`](CHANGELOG.md) contains a draft for a proposed first public release, `v0.1.0`.
It is a notes draft only; the package metadata currently reports version `0.3.0`, so reconcile the
version and verify the notes against the tagged commit before publishing a release.
