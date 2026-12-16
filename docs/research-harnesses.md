# Research harnesses: choose, verify, and integrate deliberately

**Status:** guidance and evaluation checklist, not a feature claim. As of 2026-12-16, Orquesta
exposes model, document, image, job, and local-registry tools over MCP stdio. It does **not** search
the public web, call Consensus/Perplexity/Scholar/OpenAlex/arXiv/Crossref/DOAJ, accept voice or
screen input, expose a mobile endpoint, verify citations, or run automatic tool-watch jobs.
The recipes in this repo are manual client/user workflows. A client remains responsible for
choosing and sequencing tools.

## Route one question to one useful harness

```text
Voice / screen / mobile / CLI
          |
          | supported client or manual hand-off; not an Orquesta input API
          v
   User + MCP client/orchestrator ---- selects one research harness
          |                                      |
          | optional MCP stdio call              v
          +--> Orquesta tools              papers / web pages / metadata
                    |                             |
                    |                         verify at source
                    +-------------+---------------+
                                  v
                      verified fact / inference /
                         [to confirm] / omission
                                  |
                                  v
                    user-reviewed deliverable
```

Choose by question type, not by brand count. Search results are leads, not proof. For a strict
zero-charge task, do not call a paid API or enable account overage; use an access route whose current
terms you have checked. “Free tier” is not a promise that a user's account cannot incur a charge.

## Critical harness matrix

| Harness | Real strength | Blind spots and failure modes | Cost / latency risk | Use it when; discard it when |
|---|---|---|---|---|
| **Orquesta MCP stdio** | Executes explicit `ask_model`, `analyze_documents`, `image_submit`, and job/status calls; YAML gates provider keys, limits, and document paths. Short calls return directly; longer model/document calls can return a persistent `job_id`. | Not a search engine, browser, citation checker, workflow router, voice UI, or mobile bridge. A model response is not evidence verification. Local JSON job records do not make a distributed queue. | Provider calls can be billed to the user's provider account. Tool wait defaults to 22 s; provider completion may take longer and timing is not guaranteed. | Use for a requested operation, not for discovering sources. Discard if the needed provider key is absent, budget is not approved, files are outside `allowed_dirs`, or a client cannot use local stdio. |
| **Consensus** | Research-oriented discovery and synthesis over scholarly papers; its docs describe paper-linked answers and paper search/MCP/API options. | Search coverage, relevance, and vendor summaries are not proof of truth or consensus. Open the cited paper, check its population/method/limitations, and look for disagreement. | Account usage is shared across app/API/MCP; plans, quotas, rate limits, and additional-use settings can change. Treat API/MCP as potentially billable. | Use for an initial literature map or finding candidate papers. Discard for general news, when usage is not approved, or when primary text/citations cannot be inspected. |
| **Perplexity Search / Agent** | Search API returns ranked pages with URLs and extracted snippets; its docs distinguish this from Agent API, which can generate a cited answer. Useful for current web discovery. | Search snippets are not full pages; ranking, coverage, cache/date fields, and source quality vary. A cited generated answer still needs source-level review. | Search API is billed per successful request; Agent API can bill tokens and tools. Rate limits and pricing change. | Use one or a few targeted queries for current web leads. Discard for strict zero-spend API work, primary scientific evidence, or when the cited page cannot be opened and checked. |
| **Google Scholar (manual UI)** | Broad scholarly discovery, citation trails, “Cited by,” related articles, and access links that may include publisher, repository, or library copies. | Coverage and ranking are opaque; records can be duplicated or incomplete. Full text may require a publisher or library subscription. Google's help says it does not provide bulk access and asks automated clients to respect `robots.txt`; do not scrape it. | Manual search has no API billing claim here; subscriptions may be needed for full text. Automated access risks blocks and terms violations. | Use as a human-operated discovery and citation-trail interface. Discard for unattended harvesting, reproducible bulk pipelines, or as the sole source of evidence. |
| **OpenAlex** | Structured scholarly metadata graph with works/authors/sources and filter/search/group operations; useful for DOI and record cross-checks. | Metadata and entity matching can be incomplete or merged; metadata is not the paper's full text or a quality rating. A DOI match confirms a record, not a claim. | Official docs describe keyless/free-to-start access and a free API budget, plus paid usage/plans. Do not configure paid top-ups for a zero-cost task. | Use for structured metadata discovery and cross-checking. Discard when the claim requires reading the paper, or if you cannot bound the account budget. |
| **arXiv API** | Direct discovery of arXiv e-prints and their metadata/versions; useful for preprints and fast-moving technical topics. | An e-print is not thereby peer reviewed; revisions can differ. The API covers arXiv, not the entire literature. Do not redistribute papers without checking their license. | The API is offered for public use but rate-limited; arXiv's terms specify at most one legacy API request every three seconds, one connection at a time. | Use when preprints are relevant and label them as such. Discard as the only source for peer-reviewed clinical or policy conclusions. |
| **Crossref REST API** | DOI lookup and deposited bibliographic metadata, including query/filter/cursor access. Useful to check that a DOI/title record exists and inspect metadata. | Deposited metadata can be missing or wrong; it does not validate the research claim, peer review, or full text. An identifier match is not source verification. | Public access needs no registration; polite and premium pools have different rate limits. Metadata Plus is a paid service. Respect response headers and current limits. | Use for DOI/bibliography checks. Discard when you need full text or evidence for a claim. |
| **DOAJ** | Directory/search API for indexed open-access journals and article records; useful for OA discovery and declared license metadata. | It is a curated index, not all scholarly works; not all fields exist on every record. An index entry does not establish article quality or truth. | Current API docs distinguish public routes from publisher/authenticated routes; they do not establish that every usage path is cost-free. Check current terms before API use. | Use for OA-journal/article discovery and license leads. Discard for comprehensive literature searches or claims of peer-review quality without checking the journal and article. |
| **Voice / desktop / mobile assistant** | Low-friction capture, dictation, visual context, and interactive steering for users who prefer speaking or screen-based work. | UI access does not imply access to this local server, its files, or any MCP connector. Screen/microphone data is sensitive; plans, regions, permissions, and capabilities vary. Voice output can still be wrong. | Usage is governed by each vendor's plan/limits; screen control may require OS permissions and can affect private data. | Use as an input surface for non-sensitive tasks. Discard if it cannot connect through a documented, least-privilege client path, or if exact reproducibility/source citations are required. |

### Interfaces and connectivity: what is verified

- OpenAI's official **Skydive** announcement dated 2026-12-14 describes a voice/text computer-control
  interface inside the ChatGPT macOS app. The official help page says macOS 26 or later and describes
  plan/region-dependent rollout; usage draws from existing plan allowances. This is a vendor UI, not
  a feature implemented by Orquesta; the cited official page does not document a Skydive API or an
  MCP connection to this server.
- OpenAI's current Voice help describes web/mobile/desktop voice and connected apps subject to plan,
  workspace, and feature availability. That does not establish that a given client can connect to a
  local `stdio` process from a phone.
- This server is configured as a local stdio child process. Do not expose it through an improvised
  tunnel, unauthenticated HTTP endpoint, browser extension, or unofficial connector. For remote use,
  require a client and transport documented by their maintainers, authentication, explicit scopes,
  and a separate security review.
- Orquesta accepts configured provider API keys through environment settings. It does not implement
  OAuth account linking for Consensus, Perplexity, Google, or mobile/desktop apps. Never paste a
  secret into a prompt, commit it, or put it in `config/providers.yaml`. A consumer subscription does
  not automatically authorize or fund a separate provider API request.

## First-pass precision protocol

Before calling a harness, write a compact task contract. This reduces unnecessary searches and
rewrites; it cannot guarantee a correct first answer.

```text
Goal / decision:
Scope (topic, population/product, date range, locale):
Allowed sources / excluded sources:
One harness and why:
Exact output (format, audience, length):
Acceptance checks (observable):
Cost, privacy, and latency limits:
Stop condition:
```

Rules:

1. Use one harness for discovery and one authoritative source for each material claim. Add another
   search only to resolve a named gap or a material conflict.
2. Keep the first query set small and distinct. Do not send the full conversation when a short
   task contract and a few verified sources suffice.
3. Stop when every acceptance check passes. Do not re-prompt for stylistic preference alone; do not
   rewrite an accepted result unless a source, requirement, or test changed.
4. For a direct local lookup, prefer a normal tool call. Orquesta's default tool deadline is 22 s;
   long model/document work may return a `job_id`. Poll with `job_status`. The job record persists
   in `outputs/jobs.json`, but an in-flight model task may be marked failed after a process restart.
   Do not use jobs for external harnesses that this server does not implement.
5. Budget one targeted follow-up when an acceptance check fails. State the missing check and the
   smallest extra context needed; never repeat the same broad prompt unchanged.

## Evidence and reference contract

Mark every substantive statement as one of:

- **`[VERIFIED]`** — checked directly in the cited source or repository file. Include a stable URL
  or path, title/author/date when available, and the exact passage/table/section supporting it.
- **`[INFERENCE]`** — a reasoned conclusion from listed evidence. State the inference and avoid
  presenting it as a directly measured fact.
- **`[TO CONFIRM]`** — a source, date, DOI, author, metric, or result could not be checked. Either
  leave the claim out or retain the label visibly.

For academic work, preserve the source title, authors, year, DOI/URL, version, venue, and access
date as provided; do not invent missing fields. Open the paper or official record before quoting a
claim. Crossref/OpenAlex can check metadata, not the truth of an abstract. Label arXiv items as
preprints unless the publication record confirms otherwise. Check for corrections/retractions when
material. Citations returned by an AI harness are leads, not proof; never fabricate a DOI, quote,
author, benchmark, or citation.

## Intake checklist for a new portal or harness

This is a manual review, not an automatic monitor. Re-check the official documentation before
adoption and record the review date.

| Gate | Evidence required to proceed |
|---|---|
| Purpose | Specific user task and gap not already served by a current tool |
| Official support | Vendor-maintained docs for API/MCP/client/transport and lifecycle |
| Evidence quality | Source coverage, citation format, retrieval dates, correction/version signals |
| Cost and latency | Current plan/rate card, quotas, overage controls, timeouts, failure behavior |
| Privacy and credentials | Data sent, retention/training terms, auth/scopes, secret storage, revocation |
| Compatibility | Supported OS/client and documented local/remote transport; no unofficial tunnel |
| Maintainability | Mockable contract tests, no network in CI, bounded dependency and failure modes |
| Decision | `adopt`, `manual-only`, `defer`, or `reject`, with reason, owner, and next review trigger |

Do not add an API key to the repo, use a “free” tier without checking overage settings, or add a
vendor/model ID to `config/providers.yaml` as part of this documentation-only integration map.

## Official sources checked

Checked on **2026-12-16**. Plans, availability, pricing, coverage, and rate limits change; re-open
these pages before an implementation or user-cost estimate. Vendor descriptions are attributed
claims, not independent benchmarks.

| Source | Used for |
|---|---|
| [OpenAI: Meet Skydive](https://openai.com/index/meet-skydive/) and [Skydive access/help](https://learn.chatgpt.com/docs/features/skydive) | Desktop surface, launch scope, permissions, usage limits |
| [OpenAI: ChatGPT Voice](https://help.openai.com/en/articles/20001274-chatgpt-voice) | Voice, connected apps, plan/workspace constraints |
| [Consensus: What is Consensus?](https://docs.consensus.app/get-started/what-is-consensus) and [API plans/access](https://docs.consensus.app/api-plans-and-access) | Paper search, product claims, usage/rate-limit model |
| [Perplexity: Search API](https://docs.perplexity.ai/docs/search/overview) and [pricing](https://docs.perplexity.ai/docs/getting-started/pricing) | Search results versus generated answers; billing surfaces |
| [Google Scholar Search Help](https://scholar.google.com/intl/en/scholar/help.html) | Manual search, access links, automation/bulk-access caveats |
| [OpenAlex API](https://help.openalex.org/api/) and [pricing/access](https://help.openalex.org/access/pricing/) | Metadata endpoints and free/paid service boundary |
| [arXiv API manual](https://info.arxiv.org/help/api/user-manual.html) and [API terms](https://info.arxiv.org/help/api/tou.html) | Preprint metadata, API limits, content/licensing cautions |
| [Crossref REST API access/authentication](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/) and [API reference](https://api.crossref.org/swagger-docs) | DOI metadata, access pools, rate limits |
| [DOAJ API docs](https://doaj.org/api/v4/docs) | Current API version and public/publisher endpoint distinctions |
