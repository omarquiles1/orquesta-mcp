# Changelog

## 0.1.0 — draft for a proposed first public release

> Draft only. `pyproject.toml` currently identifies the package as `0.3.0`.
> Align the package version and verify every item against the release commit before tagging.

- Provide a stdio MCP server for explicit model requests to configured DeepSeek, OpenAI, xAI,
  and Gemini providers.
- Expose document analysis through Gemini, restricted to configured allowed directories.
- Submit image-generation requests through the configured fal.ai queue and return a job ID.
- Return long-running work as pollable jobs, with local persisted state and a configurable tool
  deadline.
- Configure provider models, limits, retries, document permissions, and optional budget controls
  declaratively in `config/providers.yaml`.
- Include an offline test suite that uses mocks and does not make provider API calls.

### Known limitations

- Provider API usage may be billed by the respective provider; credentials and accounts are not
  included.
- Job state is local JSON, not a distributed queue.
- Document analysis and image generation depend on Gemini and fal.ai, respectively.
- No automatic model selection, multi-agent orchestration, X search, or provider-side completion
  time guarantee is included.
