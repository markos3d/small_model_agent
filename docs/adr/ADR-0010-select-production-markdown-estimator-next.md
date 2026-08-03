# ADR-0010 — Select the Production Markdown Estimator Next

## Status

Accepted for Phase 4 work order only. The production Markdown estimator
adapter, algorithm, identity, configuration, and implementation remain
unresolved.

## Context

ADR-0005 establishes `AggregatedContextSections` as the direct structured
source for renderers. ADR-0006 requires representation-specific accounting to
measure a complete accepted rendering. ADR-0007 selects Markdown first,
ADR-0008 defines and now implements its exact Unicode representation, and
ADR-0009 defines and now implements Markdown full-packet accounting around the
`ContextMarkdownTokenEstimatorPort` seam.

The accounting implementation is presently exercised only with injected test
estimators. It can validate estimator evidence and derive exact budget fit, but
there is no production adapter that can supply an estimate. Three meaningful
directions are now available:

1. select and define a production Markdown estimator adapter
2. define policy for a successful `exceeds_budget` accounting result
3. specify the independent JSON renderer

An over-budget policy can be specified from the existing accounting contract,
but selecting recovery behavior before a production estimator exists would
leave the policy without production budget evidence and could prematurely
couple truncation, omission, reallocation, or failure behavior to an unknown
estimation contract. Starting JSON next is also valid, but it would open a
second representation and later require separate JSON accounting while the
first representation still cannot produce production accounting evidence.

Completing the existing Markdown accounting seam therefore provides greater
leverage and locality than opening either downstream policy or a second
renderer seam.

## Decision

The next Phase 4 architectural interface to specify will be the production
Markdown token-estimator adapter that satisfies the existing
`ContextMarkdownTokenEstimatorPort`.

This is a work-order decision, not an adapter interface or implementation. It
does not select an estimation algorithm, tokenizer, target model relationship,
local artifact format, dependency, configuration source, estimator identity or
version, initialization behavior, caching behavior, or exception policy. Those
observable semantics must be accepted explicitly before implementation.

The future adapter must consume the exact `RenderedContextMarkdown` supplied in
one `ContextMarkdownTokenEstimateRequest` and return one
`ContextMarkdownTokenEstimate` that preserves that exact rendered object and
the adapter's own complete estimator identity. It must estimate the complete
Unicode Markdown representation once through the existing port. It must not
reuse or promote the repository-input estimator or its identity, sum existing
section or repository estimates, normalize or mutate the rendering, create
packet bytes, or alter the accepted accounting outcomes.

The over-budget direction remains subsequent. Under ADR-0009,
`exceeds_budget` continues to be successful immutable accounting evidence, not
a failure and not permission to truncate, omit, reallocate, re-render, retry,
or select another representation.

The JSON direction also remains subsequent and independent. A future JSON
renderer must still consume `AggregatedContextSections` directly, preserve its
exact aggregate, define its own representation interface, and obtain its own
representation-specific accounting evidence. Neither the Markdown renderer nor
its estimator establishes JSON output or JSON budget fit.

## Constraints

- `AggregatedContextSections` remains the direct canonical structured renderer
  source and no behavior-free assembly wrapper is introduced.
- `RenderedContextMarkdown` remains the exact Unicode `text/markdown`
  representation accepted by ADR-0008; no encoding or byte contract is added.
- `canonical_context_markdown_accounting` version 1 and its existing estimator
  port, one-call rule, evidence checks, failure order, maximum traversal, and
  budget-fit semantics remain unchanged.
- Existing upstream failures continue to bypass estimation and pass through by
  identity.
- Existing section allocations, repository-input estimates, and
  remaining-capacity values keep their narrower meanings.
- `SerializedContext`, `ContextExplanation`, and `StoredContextPacket` version
  1 remain separate, unchanged, and pre-aggregation. Existing `TaskSession`
  ownership, cardinality, identity, and lookup decisions remain scoped only to
  that stored-packet contract.
- This decision adds no estimator adapter, algorithm, dependency, model
  invocation, over-budget policy, JSON behavior, persistence, explanation
  integration, CLI behavior, or runtime wiring.

## Consequences

Positive:

- the next slice completes the already accepted Markdown accounting seam before
  introducing another downstream or representation-specific seam
- future over-budget policy can be evaluated against production estimator
  evidence rather than test-only estimates
- JSON remains independently designable and cannot inherit Markdown evidence
- the current renderer, accounting, and source-continuity interfaces stay
  unchanged

Negative:

- over-budget recovery behavior remains unavailable
- machine-readable JSON rendering and accounting remain unavailable
- production estimator implementation remains blocked until its complete
  observable adapter contract is accepted
