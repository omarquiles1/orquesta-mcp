# Orquesta MCP

**Delegate model, document, and image work from Claude Code without turning the MCP server into another orchestrator.**
Orquesta uses stdio, returns short work directly, and persists longer jobs for later polling.
Provider access, document permissions, and optional daily spending limits are configured explicitly.

**¿Hablas español y no eres técnico?** Empieza por la [guía rápida](docs/GUIA-RAPIDA.md).

**Not only for AI developers.** Orquesta ships ready-made *everyday recipes* (review a contract, compare
quotes, get a cross-checked second opinion, summarize a document, draft a message, prepare a consumer
complaint) that guide the assistant to use free steps first and to ask before any paid call.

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

### Status dashboard

This is a **design/status snapshot**, not a live health check:

| Route / mode | What happens | Provider cost |
|---|---|---|
| MCP `stdio` | The client starts a local server process; protocol messages use stdin/stdout. | None by itself |
| Fast path | Work completing within `tool_deadline_s` (default 22 s) returns directly. | Depends on the tool/provider |
| Async path | Long model/document work returns `PENDIENTE job_id=...`; `job_status` reads persisted state in `outputs/jobs.json`. | Depends on the provider; not a completion-time guarantee |
| Offline checks | `uv run ruff check` and `uv run pytest -q`; tests use mocks/fakes and make no provider API calls. | 0 provider API charges |
| Live provider call | `list_providers` shows whether a key is present, never its value. Missing keys fail before the call; configured calls may be billed by that provider. | May incur a charge |

```text
Illustrative only — not a live configuration or real job history

list_providers:   deepseek [ok] · openai [falta OPENAI_API_KEY]
                  my_gateway [ok] · image_submit [falta FAL_KEY]

job_status:       EN_CURSO job_id=ask-<id>
                  COMPLETADO job_id=img-<id>  ruta: outputs/images/<file>.png
                  FALLIDO job_id=docs-<id>    ERROR: <actionable reason>
```

`[ok]` means a non-empty key was found; it does not validate the key, check account balance, or
prove the remote service is available. The daily budget is an estimate based on configured prices,
not a provider-side hard billing limit.

## What it is (and is not)

| Role | Responsibility |
|---|---|
| Claude Code, or another MCP client | Chooses tools, decides when to call them, and interprets results |
| Orquesta MCP | Executes the requested operation; it does not select models or make orchestration decisions |
| Configured provider | Performs model, document-analysis, or image-generation work |

This is **not** a multi-agent runtime. The `skills/` folder is an app-specific registry queried through MCP tools; it is not automatically discovered as Copilot CLI skills. This repository's native Copilot CLI skills live under `.github/skills/` (`mcp-stdio-safety`, `autoskills-from-evidence`, and `readme-visual-guide`). Copilot CLI documents `SKILL.md` discovery under `.github/skills/`, `.agents/skills/`, and `.claude/skills/`. Its documented frontmatter includes `name` and `description`; compatibility with this registry's additional `skill.json` contract is not assumed.

### Capability maturity

| Capability | Runs in this repository today | User-configurable / manual | External or not implemented |
|---|---|---|---|
| Model call | `ask_model` over OpenAI Chat Completions-compatible endpoints; explicit provider/model. | Add a provider entry and its own key name in YAML/`.env`. | No automatic task router or model selection. |
| Documents | `analyze_documents` uses Gemini and enforces `documents.allowed_dirs`. | Choose trusted paths and the Gemini key. | Other document providers need implementation; recipes do not add them. |
| Images/jobs | `image_submit`, `job_status`, `list_jobs`; image queue is fal.ai. | Configure its existing models/limits. | No generic image-provider adapter or guaranteed provider completion. |
| Research/voice/mobile | None of these are Orquesta server tools. | Follow the linked manual recipes with a supported client/harness. | No bundled Consensus, Perplexity, Scholar, voice, screen, or mobile connector. |
| Project integration | Local MCP `stdio` process. | Configure a client to launch the checkout; project-scoped Claude Code example below. | Not a tested installable Python plugin/library. |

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

To diagnose the installation locally (no network, no cost, key values never shown), run:

```sh
uv run megacerebro-mcp --check
```

It reports config validity, which keys are present, missing document folders, `.env` permissions,
and whether a daily cap is set. In Claude Code, `list_providers` checks the same configuration
without making a provider request.

Review `config/providers.yaml` before connecting the server. In a source checkout,
`documents.allowed_dirs` defaults to `./documents` under the checkout root. In a wheel install it
defaults under the launch directory; relative paths in a custom `config/providers.yaml` resolve
from its project root. Absolute paths are allowed only when explicitly configured, and files outside
the resolved allow-list are rejected.

Register the server with Claude Code, replacing the placeholder with the absolute checkout path:

```sh
claude mcp add orquesta-mcp --scope user -- uv run --directory "/path/to/orquesta-mcp" megacerebro-mcp
```

PowerShell form:

```powershell
claude mcp add orquesta-mcp --scope user -- uv run --directory "C:\path\to\orquesta-mcp" megacerebro-mcp
```

The `megacerebro-mcp` executable and `MEGACEREBRO_*` environment prefix are retained for compatibility. The Claude Code server entry is named `orquesta-mcp`. Check registration with `claude mcp list`, then open `/mcp` in Claude Code.

### Use from an existing project

For a team-shared Claude Code setup, keep Orquesta as a version-pinned submodule/sidecar instead of
copying its source into the host application:

```sh
# Run from the existing project's root.
git submodule add https://github.com/omarquiles1/orquesta-mcp.git tools/orquesta-mcp
git -C tools/orquesta-mcp rev-parse HEAD  # review the revision; the host repo records this submodule pointer
cd tools/orquesta-mcp
uv sync
cp .env.example .env
cd ../..
```

In PowerShell, replace the copy command with `Copy-Item .env.example .env`.

Add a project-root `.mcp.json` to the host project. This launcher contains no keys and can be
committed; each developer fills only their local `tools/orquesta-mcp/.env` (ignored by Git):

```json
{
  "mcpServers": {
    "orquesta-mcp": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "${CLAUDE_PROJECT_DIR:-.}/tools/orquesta-mcp",
        "megacerebro-mcp"
      ]
    }
  }
}
```

Restart Claude Code, approve the project server, then check `claude mcp list` or `/mcp`. Claude
Code documents project-scoped `.mcp.json` and variable expansion in command arguments
([MCP setup](https://code.claude.com/docs/en/mcp-quickstart)). Other clients need their own
documented `stdio` command/argument configuration; schemas are not interchangeable by assumption.
An MCP stdio server runs locally with the host's privileges, so review the pinned source and do not
put credentials in the shared `.mcp.json`.

The wheel includes `config/providers.yaml` as distribution data. Install it into an existing uv
project with a pinned Git revision:

```sh
uv add "megacerebro-mcp @ git+https://github.com/omarquiles1/orquesta-mcp.git@<commit>"
```

The installed `megacerebro-mcp` command reads `.env`, writes `outputs/` and `logs/`, and resolves
the default `./documents` from its launch directory. It uses the packaged configuration unless
`MEGACEREBRO_PROVIDERS_FILE` is set as a real environment variable (for example in the MCP client
config): a `config/providers.yaml` or `.env` inside the launch directory cannot switch the
configuration, outputs, or log paths, because that directory may be an untrusted clone.
Relative document paths in a custom config resolve from that config's project root. Relative
`allowed_dirs` are refused when that base would be the home directory or the filesystem root (on
case-insensitive file systems `./documents` there would be the whole `Documents` folder): launch
from a project directory, use absolute paths, or set `MEGACEREBRO_PROVIDERS_FILE`. Keep provider
keys in a local `.env` in the launch directory (add it to the host project's `.gitignore`), never
in the YAML or shared MCP client config. A source checkout always reads `.env` from the checkout
root. The wheel does not bundle `conocimiento/` or `skills/`: in an installed copy the `cerebro_*`
and `skills_*` tools only work if those folders exist in the launch directory or are configured.

## Tools

Each tool declares an MCP title and hints: the three paid tools are marked as non-read-only and
*open world* (they reach external providers), so clients that honour hints can ask for confirmation;
local tools are marked read-only. An image job whose status checks fail five times in a row is
marked `FALLIDO` with the last error instead of staying `EN_CURSO`.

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
| `contrastar` | Ask the same question to up to 3 configured models in parallel to compare answers | “Cross-check this decision with contrastar and tell me where they disagree.” |
| `list_documentos` | List files in the allowed folders with size, type, and estimated maximum analysis cost (free) | “Which documents can you read? How much would analyzing them cost?” |

### Everyday recipes (MCP prompts)

Six prompts appear as slash commands in clients that support MCP prompts (in Claude Code:
`/mcp__orquesta-mcp__<name>`): `segunda_opinion`, `revisar_contrato`, `comparar_presupuestos`,
`resumir_documento`, `redactar_respuesta`, and `preparar_reclamacion`. Each one tells the assistant to
start with free steps, state the number of paid calls and their approximate cost, wait for
confirmation, flag confidential documents, and recommend a professional where appropriate. They are
instructions, not legal or financial advice.

### Basic profile

Set `MEGACEREBRO_HERRAMIENTAS=basico` in the server environment to expose only the seven everyday
tools (`ask_model`, `contrastar`, `analyze_documents`, `list_documentos`, `job_status`,
`list_providers`, `consumo`). Fewer tool definitions means less context used by the assistant.

The repository ships DeepSeek, OpenAI, xAI, and Gemini entries for `ask_model`; additional HTTPS
Chat Completions-compatible providers are configurable as described below. See
`config/providers.yaml` and `list_providers` for the configured model IDs. The xAI integration
returns a model response; it does not search X. `analyze_documents` uses Gemini's document API and
only reads paths allowed by configuration.

### Add an OpenAI Chat Completions-compatible endpoint

The YAML `providers` map is extensible. `ask_model` uses one `AsyncOpenAI` client and can call an
additional **HTTPS** endpoint that implements the OpenAI Chat Completions contract; it does not
support arbitrary REST APIs or OpenAI Responses-only endpoints. The endpoint must accept the
configured model ID and token parameter.

Add an entry to `config/providers.yaml` (replace placeholders with values verified in that provider's
official docs):

```yaml
providers:
  my_gateway:
    base_url: https://gateway.example.invalid/v1
    api_key_env: CUSTOM_LLM_API_KEY
    default_model: replace_with_verified_model_id
    models: [replace_with_verified_model_id]
```

Set its key locally in the ignored `.env`; the value is stored under the configured key name and is
included in log-secret masking:

```dotenv
MEGACEREBRO_PROVIDER_API_KEYS__CUSTOM_LLM_API_KEY=replace-locally
```

Then call `ask_model` with `provider="my_gateway"` and, if needed,
`model="replace_with_verified_model_id"`. Provider and model selection is explicit on each call;
the server does not route tasks automatically. `analyze_documents` remains Gemini-specific and
`image_submit` remains fal.ai-specific.

Add a verified `pricing` entry before relying on usage-cost reporting. If a custom model has no
price entry, its recorded cost is unknown and the daily budget cannot count that call reliably.
Pricing and daily caps are estimates, not hard provider billing controls.

### Short end-to-end demo

These are real provider operations, not part of the free test suite. Add the relevant provider keys
to `.env`, check your provider's billing, and put a document in an allowed directory before trying
the corresponding prompt:

```text
1. "Use ask_model with the deepseek provider to review this design: [paste a short design].
   Return the top three risks and one alternative."
2. "Use analyze_documents on sample.pdf and summarize its recommendations."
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
| `defaults.presupuesto_diario_usd` | Optional estimated daily cap for model, document, and image submissions; unset means no cap |
| `outputs/jobs.json` | Persisted asynchronous job state |

Keep secrets out of YAML and source control. Configure only model IDs and prices that have been checked against the providers' official documentation. Provider API usage is billed separately by each provider; the daily cap uses local estimates, refuses calls with unknown prices, and reserves each call's worst-case cost before sending it (about 2 characters per input token, up to 1,120 tokens per PDF page as documented by Gemini, plus the full `max_tokens` output, or the configured image price), so concurrent or oversized calls cannot jointly exceed the cap; the reservation is replaced by the real cost when the call ends. It is not a provider-side billing limit. Image submissions are logged when accepted; ambiguous timeouts are conservatively logged as potentially billable. When a provider reports a different model ID, the requested model's price is used and the discrepancy is logged; Gemini thinking tokens are counted as output.

## Troubleshooting

| Symptom | What to check |
|---|---|
| Claude Code cannot start the server | Confirm `uv` is installed and the `--directory` value points to this checkout; inspect `/mcp` and `logs/orquesta-mcp.log` |
| A tool reports a missing API key | Add the named variable to `.env`, then restart the MCP server |
| `PENDIENTE job_id=…` | The request is still running; call `job_status` with that ID |
| `429` or a provider timeout | Check provider limits/status and the relevant timeout/retry settings. An image-submit timeout is ambiguous: Orquesta does not retry the POST, so check the fal.ai queue before manually submitting again |
| A document path is rejected | Use a path relative to an allowed folder (`report.pdf`) or an absolute one inside it; otherwise add its trusted parent directory to `documents.allowed_dirs` and restart the server |
| Not sure what is misconfigured | Run `uv run megacerebro-mcp --check` |
| A model ID is rejected | Check `list_providers` and the provider's official model documentation, then update the YAML |
| `xai` does not search X | Expected: X search is not implemented |

## Security

Orquesta is designed so that a provider key can only reach that provider:

- **Keys stay local.** Keys are read from `.env` or real environment variables, never from the YAML,
  and are masked in logs and error messages. `.env`, `outputs/`, `logs/`, and `documents/` are
  git-ignored. `outputs/` and `logs/` are created owner-only (`0700`).
- **Keys are bound to their official hosts.** `DEEPSEEK_API_KEY`, `OPENAI_API_KEY`, `XAI_API_KEY`,
  `GEMINI_API_KEY`, and `FAL_KEY` are only sent over HTTPS to `api.deepseek.com`, `api.openai.com`,
  `api.x.ai`, `generativelanguage.googleapis.com`, and `queue.fal.run`. A modified `providers.yaml`
  pointing them elsewhere is rejected at load time and again before each request. Custom providers
  must use their own key variable.
- **fal.ai tracking URLs are validated.** The fal key is only sent to the configured queue host, even
  if a response or an edited `outputs/jobs.json` contains another URL; images download over HTTPS only.
- **Documents are allow-listed.** `analyze_documents` reads only inside `documents.allowed_dirs`
  (symlinks resolved), and relative entries are refused when they would resolve from the home
  directory or the filesystem root. Files sent to Gemini leave your machine.
- **Untrusted folders cannot reconfigure an installed copy** (see above).
- **Model output is untrusted text.** Answers from other models, documents, and images may contain
  prompt-injection attempts; the MCP client should treat them as data, not instructions.
- **Spending.** Use `presupuesto_diario_usd` *and* the provider's own billing limits; the local cap is an estimate.

Never paste keys into prompts, issues, or a shared `.mcp.json`. If a key is exposed, revoke it in the
provider dashboard first, then replace it in `.env`. To report a vulnerability, see
[`SECURITY.md`](SECURITY.md).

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
- fal.ai image submissions are single-attempt to avoid duplicate jobs; an ambiguous timeout is recorded conservatively and requires checking the provider queue before retrying manually.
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
