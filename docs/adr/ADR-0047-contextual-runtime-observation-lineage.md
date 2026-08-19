# ADR-0047 — Contextual Runtime Observation Lineage

## Status

Accepted for Phase 5 baselines B–D. This decision allocates additive contextual task
attempt, attempt-set, runtime-observation, and observation-set identities. It preserves
every version 1 user-prompt-only evidence identity and reuses only neutral runtime evidence
value types.

## Context

The existing execution-attempt and runtime-observation contracts validate the complete
user-prompt-only source chain, including its one-user-message run specification and
baseline identity. Widening those validators to contextual unions would reinterpret stored
version 1 evidence. Baselines B–D now have their own shared contextual run specification,
runner, and invocation result, but need the same exact API-observable runtime facts before
suite orchestration and traces can be built.

## Decision

Add four version 1 identities:

- `canonical_contextual_baseline_execution_attempt_set` binds exactly one additive
  contextual invocation result to every canonical suite task, in suite order;
- `ContextualBaselineTaskExecutionAttempt` is the task-keyed binding inside that set;
- `canonical_contextual_baseline_runtime_observation` binds one exact task attempt to the
  unchanged runtime, elapsed-time, token-count, and termination evidence captured by the
  ADR-0045 adapter;
- `canonical_contextual_baseline_runtime_observation_set` binds exactly one observation to
  every attempt, in canonical attempt order.

All four validate the complete contextual source chain by identity: canonical suite and
task, successful task preparation under AGENTS.md, manually selected files, or SMC context;
the corresponding canonical preparation contract; canonical contextual run specification;
canonical contextual invocation result; and exact suite task continuity. The baseline is
derived only from the retained preparation and is never duplicated.

The observation contracts reuse the existing neutral OpenAI-compatible runtime evidence,
elapsed-time, token-count, tokenizer-availability, and termination value types and their
closed reasons. Successful invocations require available elapsed-time and termination
evidence; failed invocations may retain the captured available evidence or the exact
failed-attempt unavailability quartet; successful invocations may use
`unavailable_from_api` token/version evidence but never failed-attempt reasons. Generated
token counts remain bounded by the exact run specification.

Sets reject duplicate, missing, unknown, disconnected, noncanonical, or reordered evidence
and canonicalize only caller-supplied complete collections into suite order. They add no
partial result, retry, timestamp, persistence, output, or inference.

## Consequences

Contextual suite orchestration can enforce the same sequential invoke-then-take discipline
without importing a user-prompt-only document identity. Later contextual traces retain the
complete B–D input lineage and neutral observed runtime facts. This decision performs no
model execution, network access, trace serialization, persistence, CLI wiring, or evidence
mutation.
