# Manual recipes: from request to reviewed deliverable

These are copy/paste workflow cards, not executable Orquesta workflows. The user or MCP client
chooses and orders each step. No recipe here calls an external service by itself, enables billing,
or gives Orquesta web/voice/mobile capabilities.

## Shared task card

Fill this in before starting. Keep the scope small enough to finish in one pass.

```text
Goal and decision:
Audience:
Scope / date range:
Source types allowed:
Source types excluded:
Output format and maximum length:
Acceptance checks:
Cost and privacy boundary:
Stop when:
```

## Recipe A — Evidence brief for a non-specialist

**Use for:** a bounded question where scientific papers matter.

**Choose:** Consensus *or* manual Google Scholar discovery; use Crossref/OpenAlex only for
metadata/identifier checks. Do not query every index automatically.

**Orquesta role:** optional synthesis with `ask_model` after the user supplies verified source
excerpts. The provider call can be billed; the server does not search or validate citations.

```text
Question
   -> select one paper-search harness
   -> shortlist a few relevant papers
   -> open papers; check methods, limits, year and version
   -> cross-check DOI/metadata if useful
   -> label [VERIFIED] / [INFERENCE] / [TO CONFIRM]
   -> optional ask_model draft -> human checks citations and wording
```

**Prompt for the research harness**

```text
Find up to 5 sources for: <one precise question>.
Scope: <population/topic>, <date range>, <language>.
Return title, authors, year, DOI or stable URL, source type (peer-reviewed/preprint/review),
and one relevant passage or abstract excerpt per source. Include disagreements and limitations.
Do not infer consensus from citation counts. If fewer than 3 relevant sources are found, say so.
```

**Optional `ask_model` prompt after source review**

```text
Use only the verified excerpts and references below. Do not add, repair, or invent citations,
DOIs, authors, dates, methods, or results. Write for <audience> in <format, max length>.
Mark direct findings [VERIFIED], reasoned synthesis [INFERENCE], and unresolved details
[TO CONFIRM]. Preserve source IDs exactly. If evidence is insufficient, say what is missing.
Sources: <paste short verified excerpts and stable links>
Acceptance: every factual paragraph maps to a source ID; no unsupported causal claim.
```

**Stop check:** every factual paragraph has a checked source ID; preprints and reviews are
identified; disagreements and unknowns remain visible. Otherwise make one targeted follow-up or
deliver a limitation, not an invented conclusion.

## Recipe B — Verify a new product or connector

**Use for:** a product launch, connector, MCP server, API, or changing provider claim.

**Choose:** one current-web discovery route (manual vendor search or a user-approved web harness),
then the vendor's official release notes, API docs, and pricing/security pages. Do not treat a
search-generated summary as the source.

```text
Candidate claim
   -> discover official release/docs URLs
   -> verify the feature, date, supported client/OS/region and plan
   -> inspect transport, auth scopes, data retention and cost/limits
   -> test a mockable contract locally (no real service call)
   -> record adopt / manual-only / defer / reject with evidence
```

**Copy/paste request**

```text
Assess <feature/tool> for <specific user task>. Check only current official documentation.
Return: claim; exact official URLs; supported clients/OS/regions/plans; API/MCP/transport status;
permissions and data handling; cost and quotas; known limitations; recommendation.
Separate [VERIFIED] facts from [INFERENCE] and [TO CONFIRM]. Do not call any API, create an
account, or claim an integration exists unless an official page documents it.
```

If a connector is not in the client's official catalog or lacks maintained transport/auth docs,
keep it manual-only. Never solve a missing mobile-to-local-stdio path with a public tunnel.

## Recipe C — Voice or screen input, safe tool hand-off

**Use for:** users who prefer dictation, a desktop assistant, or mobile voice.

**Choose:** a first-party client/interface available to the user's account. Interface availability
does not establish MCP connectivity.

1. Dictate the shared task card above; correct names, dates, paths, and numbers in text before
   execution.
2. Do not share screens containing credentials, private documents, personal account pages, or
   unrelated notifications. Use an approved, least-privilege client.
3. If a supported client can invoke this local stdio server, ask for one specific existing tool:
   `ask_model`, `analyze_documents`, or `image_submit`. For `analyze_documents`, use only a path
   within configured `documents.allowed_dirs`.
4. If `image_submit` returns a `job_id`, ask the client to call `job_status` with that ID; review
   the generated local file yourself. Model/document calls that return `PENDIENTE job_id=...`
   also use `job_status`.
5. Confirm the final result against the acceptance checks. A voice transcript, screen observation,
   or image is not automatically a verified fact.

**Connectivity boundary:** Orquesta is launched locally over MCP stdio. This recipe does not add a
mobile endpoint, remote transport, voice adapter, or screen-control integration. Use remote access
only when the client and transport provide documented authentication and scopes.

## Recipe D — A visual asset with a human checkpoint

**Use for:** an illustration or concept image, not a factual chart or exact diagram.

**Orquesta role:** `image_submit` queues work; `job_status` returns progress/result and a local path.
The fal.ai request may incur charges. Do not execute it just to preview this recipe.

```text
Brief + style + exclusions
   -> user/client checks prompt and cost
   -> image_submit(prompt)
   -> job_id
   -> job_status(job_id) until complete
   -> human opens and approves/rejects the local image
```

For charts, exact labels, or data graphics, use deterministic code or a diagram editor instead.
Image generation does not establish the accuracy of text, logos, or source claims.

## Completion checklist

- The deliverable matches the stated audience, format, length, and acceptance checks.
- Every external claim/reference has a stable locator and verification status.
- Missing keys, rejected paths, unknown facts, provider errors, and cost exposure are explicit.
- No secret, private source text, unsupported claim, or unnecessary conversation context was copied
  into a prompt or committed to the repository.
- Stop once these checks pass; do not spend more tokens rewriting an accepted result.
