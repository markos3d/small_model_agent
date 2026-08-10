# ADR-0014 — Select the Independent JSON Renderer Next

## Status

Accepted for Phase 4 work order only. The JSON renderer interface, identity,
representation, failures, accounting, and implementation remain unresolved.

## Context

ADR-0005 through ADR-0013 remain authoritative. The completed ADR-0013
implementation matches its accepted fail-closed contract: existing upstream
and Markdown-estimation failures pass through by identity, successful
`within_budget` accounting passes through by identity, and successful
`exceeds_budget` accounting produces one terminal
`ContextMarkdownBudgetExceededFailure` retaining the exact source-accounting
object. The responder adds no collaborator, loop, recovery, rendering,
estimation, persistence, or runtime interaction.

Three viable Phase 4 directions remain:

1. define bounded recovery authority after
   `ContextMarkdownBudgetExceededFailure`
2. specify the independent JSON renderer
3. specify production tokenizer-artifact provisioning and runtime composition

Recovery is adjacent to the completed response but is not yet the smallest
bounded direction. Before a recovery interface could be accepted, it would
have to name the owner permitted to create a different immutable source,
constrain which content and allocations that owner may change, preserve
mandatory material, identify and retain ordered attempts, give each rendering
its own accounting evidence, define a finite attempt bound, and establish a
terminal outcome. None of that authority follows from ADR-0013, whose response
is already terminal and fail-closed. Opening recovery next would therefore
combine source-planning policy, evidence history, and termination policy.

Production tokenizer-artifact provisioning and runtime composition are also
viable because the ADR-0011 adapter is implemented but manually constructed
from one explicit absolute local artifact path. That direction has broader
prerequisites: artifact ownership and placement, integrity-check timing,
configuration authority, construction and lifecycle ownership, error exposure,
and bootstrap or CLI composition must be separated and accepted before wiring.
Combining those deployment-facing decisions is larger than one
representation-interface specification and could expose the existing Markdown
path before its runtime failure boundary is deliberately composed.

The independent JSON renderer is the smallest unblocked direction. ADR-0005
already establishes the complete `AggregatedContextSections` source and its
evidence continuity, ADR-0006 establishes render-before-accounting and
representation-specific evidence, and ADR-0007's Markdown-first sequencing has
been satisfied through implemented Markdown rendering, accounting, production
estimation, and fail-closed response. JSON can now be specified as a separate
representation without changing or composing the completed Markdown path.

## Decision

The next Phase 4 architectural interface to specify will be the independent
JSON renderer.

This is a work-order decision only, not a JSON renderer interface. It does not
select or define renderer identity or version, request or result types, JSON
shape, field names, ordering, null or empty-value behavior, number or string
projection, escaping, whitespace, canonicalization, media type, text or byte
output, encoding, validation, failure outcomes, implementation sharing, or
accounting behavior. Those observable semantics require a later accepted
contract before implementation.

The future specification must start from ADR-0005's direct successful
`AggregatedContextSections` source and ADR-0006's independent,
representation-specific evidence rule. It must not derive JSON from Markdown,
reuse Markdown accounting as JSON evidence, treat the terminal Markdown budget
failure as a JSON fallback request, or connect the aggregate to the separate
`SerializedContext` → `ContextExplanation` → `StoredContextPacket` version 1
lineage. Existing upstream failures must retain their accepted bypass and
identity continuity at any future renderer seam; this decision adds no new
failure, translation, inspection, or recovery behavior.

Bounded recovery remains deferred. `ContextMarkdownBudgetExceededFailure`
continues to be terminal and fail-closed, its exact `source_accounting` identity
continues to retain successful immutable ADR-0009 `exceeds_budget` evidence,
and no caller receives authority to create or request another attempt.

Tokenizer-artifact provisioning and runtime composition also remain deferred.
The production estimator remains explicitly and manually constructible under
ADR-0011; this decision adds no artifact source, location, installation,
download, configuration, bootstrap, lifecycle, CLI, or runtime wiring rule.

## Constraints

- ADR-0009's accounting behavior, upstream-failure bypass, exact Markdown
  evidence continuity, estimator validation order, one-call estimator rule,
  maximum traversal, and budget calculations remain unchanged.
- `exceeds_budget` remains successful immutable nested accounting evidence and
  grants no recovery or mutation authority.
- ADR-0013's terminal fail-closed response and exact `source_accounting`
  identity continuity remain unchanged.
- Every future representation retains its own evidence; Markdown rendering,
  accounting, and failure evidence cannot establish JSON output or budget fit.
- `SerializedContext`, `ContextExplanation`, and `StoredContextPacket` version
  1 remain separate, unchanged, and pre-aggregation. Existing `TaskSession`
  ownership, cardinality, identity, lookup, and persistence decisions remain
  scoped only to that lineage.
- This decision grants and implements no truncation, omission, reallocation,
  re-rendering, re-estimation, retry, mutation, recovery, persistence,
  encoding, artifact provisioning, runtime wiring, CLI or configuration
  behavior, JSON behavior, model invocation, or lineage change.

## Consequences

Positive:

- the next interface slice has one independent representation and an already
  accepted direct source seam
- the completed Markdown path and terminal budget-response boundary remain
  closed and unchanged
- JSON cannot silently inherit Markdown representation or accounting evidence
- recovery and deployment authority remain explicit future decisions rather
  than implied behavior

Negative:

- JSON output and accounting remain unavailable until later interface and
  implementation slices are accepted and completed
- an over-budget Markdown response remains terminal with no recovery path
- the production estimator remains manually composed from a provisioned local
  artifact
