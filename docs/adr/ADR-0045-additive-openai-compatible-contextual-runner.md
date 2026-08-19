# ADR-0045 — Additive OpenAI-Compatible Contextual Runner

## Status

Accepted for Phase 5 baselines B–D. This decision adds a sibling production runner
mapping for `canonical_contextual_baseline_run_specification` version 1 while preserving
the existing `user_prompt_only` port, response, request mapping, evidence slot, adapter,
executor, traces, and persistence unchanged.

## Context

ADR-0026 fixes the production `user_prompt_only` adapter to one exact `user` message and
binds its port and response types to `UserPromptOnlyRunSpecificationSuccess`. The three
contextual baselines instead have one exact `system` message followed by one exact `user`
message under their own closed run-specification identity. Widening the existing port or
response to a union would retroactively change the interface that owns immutable version 1
evidence; coercing a contextual specification into the user-prompt-only type would erase
its baseline lineage.

## Decision

Add `ContextualBaselineRunnerPort` beside the unchanged user-prompt-only port. Its single
`invoke` operation accepts only `ContextualBaselineRunSpecificationSuccess` and returns a
new `ContextualBaselineRunnerResponse` carrying that exact source object and the raw
generated text. A sibling evidence-taking port adds the same take-once invocation-evidence
capability without changing either existing user-prompt-only port.

The production adapter is `OpenAiCompatibleContextualBaselineRunner`. It uses the same
explicit `OpenAiCompatibleRunnerEndpointConfiguration`, transport contract, fixed
`/v1/chat/completions` path, response admission, runtime evidence, monotonic elapsed-time
measurement, usage evidence, termination evidence, single-slot overwrite-and-take
discipline, and no-retry sanitized failure behavior accepted by ADR-0026. Its sole request
mapping difference is that `messages` preserves the contextual specification's exact
ordered `system` then `user` messages. The other closed fields remain exactly `model`,
`temperature: 0`, `max_tokens`, `chat_template_kwargs.enable_thinking`, and
`stream: false`; no additional field is admitted.

The contextual adapter declares its own argument-free sanitized invocation marker. It
performs one non-streaming request, follows no redirects, logs nothing, and exposes no
endpoint, status, body, exception, prompt, or output evidence on failure. As with
ADR-0026, the OpenAI-compatible protocol cannot prove the immutable weights revision;
binding the served model to `unsloth/Qwen3.8-27B-NVFP4` at revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` remains a deployment obligation while the
closed run specification retains that identity.

The shared transport and response-admission implementation is an internal locality choice,
not a new public runner interface. Tests must prove the original adapter's request bytes,
response judgments, evidence, and failure behavior remain unchanged while the sibling maps
both contextual messages exactly.

## Consequences

Baselines B–D gain a production-capable mapping without masquerading as or widening
`user_prompt_only`. The two adapters share the same observable runtime semantics but retain
distinct source types and future evidence lineages. Contextual invocation results,
observations, suite orchestration, trace documents, persistence, and CLI ownership remain
additive later slices; this decision performs no model execution or network access.
