# ADR-0046 — Shared Contextual Invocation Result

## Status

Accepted for Phase 5 baselines B–D. This decision fixes one additive invocation-result
identity and executor over the shared contextual run specification. It does not change or
reuse the version 1 `user_prompt_only` invocation-result identity.

## Context

AGENTS.md, manually selected files, and SMC context have distinct input-preparation
lineages but intentionally converge on `canonical_contextual_baseline_run_specification`
version 1 and the ADR-0045 runner port. The invocation boundary makes the same judgments
for all three: runner exception, source-specification continuity, missing output, invalid
output, empty output, or exact non-empty generated text. Three baseline-specific copies
would encode no additional evidence; reusing `canonical_user_prompt_only_invocation_result`
would falsely place contextual attempts in the immutable user-prompt-only lineage.

## Decision

Add `canonical_contextual_baseline_invocation_result` version 1. Success retains the exact
`ContextualBaselineRunSpecificationSuccess` object and exact non-empty generated text.
Failure retains that exact source and one closed reason from the same five-value vocabulary:
`runner_exception`, `inconsistent_run_specification`, `missing_output`, `invalid_output`,
or `empty_output`.

`ContextualBaselineRunExecutor` accepts the existing contextual run-specification result
union, passes every upstream non-success through unchanged by identity, invokes the
ADR-0045 port exactly once for success, catches every runner exception into the sanitized
`runner_exception` reason, and owns all response/output judgments. It does not take runtime
evidence; the later suite orchestration must take the adapter's single-slot evidence
immediately after every boundary-crossing result, matching the existing orchestration
discipline without changing either runner port.

The source preparation inside the shared run specification remains the authoritative
baseline discriminator. No redundant baseline field is added, and no B–D result may enter
the user-prompt-only attempt, observation, trace, sheet, scorer-provenance, or persistence
identities.

## Consequences

One executor covers B–D with a small interface while every result retains its distinct
input lineage. Later contextual attempt, observation, trace, and persistence documents can
build on this additive identity. This decision adds no retry, fallback, logging, model
execution, network access, persistence, CLI behavior, or immutable-evidence mutation.
