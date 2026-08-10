# ADR-0016 — Select Independent JSON Full-Packet Accounting Next

## Status

Accepted for Phase 4 work order only. The JSON full-packet accounting
interface, estimator seam, evidence, outcomes, response, and implementation
remain unresolved.

## Context

ADR-0005 through ADR-0015 remain authoritative. ADR-0015 defines the exact
independent `canonical_context_json` version 1 representation, and that renderer
is now implemented and tested directly at the application seam. A successful
render preserves the exact `AggregatedContextSections` object by identity in
one immutable `RenderedContextJson`; existing upstream failures pass through
unchanged by identity. The representation is complete deterministic Unicode
JSON text, including its accepted field order, compact separators, ASCII
escaping, and final LF, and it has no Markdown, accounting, persistence, or
runtime dependency.

Three viable Phase 4 directions remain:

1. specify independent JSON full-packet accounting
2. define bounded recovery authority after the terminal Markdown budget
   failure
3. specify production tokenizer-artifact provisioning and runtime composition

JSON full-packet accounting is the smallest unblocked direction. ADR-0006
already requires accounting to follow an exact completed renderer and makes
its evidence representation-specific. The completed JSON renderer now provides
that exact input without requiring a new source planner, representation, or
deployment seam. The next contract can therefore be bounded around the JSON
rendering result while leaving Markdown behavior unchanged.

Bounded recovery remains broader. It still requires explicit ownership of
source-changing authority, immutable ordered attempt evidence, a finite attempt
bound, per-rendering accounting, and a terminal outcome. None of that authority
follows from ADR-0013, whose `ContextMarkdownBudgetExceededFailure` remains
terminal and fail-closed.

Tokenizer-artifact provisioning and runtime composition also remain broader.
They require separate decisions about artifact ownership, placement, integrity,
configuration, construction, lifecycle, and failure exposure before any
bootstrap or CLI wiring. Opening that deployment surface is not required to
specify accounting at the completed in-process JSON seam.

## Decision

The next Phase 4 architectural interface to specify will be independent JSON
full-packet accounting over the completed `canonical_context_json` version 1
rendering.

This is a work-order decision only, not a JSON accounting interface. It does
not select or define an accounting identity or version, request or result
types, estimator port, estimator identity, tokenizer or target-model
relationship, invocation count, validation order, maximum-context traversal,
budget outcomes, failure types, exception policy, or response to a future
over-budget JSON result. Those observable semantics require a later accepted
contract before implementation.

The future specification must consume the complete exact
`RenderedContextJson`, retain that exact object and its exact
`source_context_sections` by identity, and account for the complete accepted
JSON text, including every renderer-owned syntax, escape, separator, and final
LF. It must obtain JSON-specific estimator and accounting evidence. Existing
section allocations, repository-input estimates, Markdown estimates, Markdown
accounting, and Markdown budget outcomes cannot be relabeled, summed, reused,
or promoted as evidence of JSON token cost or budget fit.

Existing repository retrieval, loading, and input-estimation failures must
continue to bypass downstream estimator interaction and pass through unchanged
by identity at the future accounting seam. The future specification must not
reconstruct an equal JSON rendering or aggregate in place of either exact
source object.

ADR-0009 remains unchanged. Markdown accounting continues to consume the exact
`RenderedContextMarkdown`, retain its exact aggregate, call its accepted
estimator once after successful Markdown rendering, validate estimator evidence
in its accepted order, derive the authoritative maximum through its accepted
source traversal, and produce immutable `within_budget` or `exceeds_budget`
evidence. This decision neither changes that behavior nor establishes any JSON
accounting behavior from it.

ADR-0013 also remains unchanged. `ContextMarkdownBudgetExceededFailure` remains
terminal and fail-closed and retains its exact successful `exceeds_budget`
Markdown accounting object by identity. It is not a JSON accounting request,
does not cause JSON rendering or accounting, and grants no retry, fallback,
recovery, or source-changing authority.

The separate pre-aggregation `SerializedContext` → `ContextExplanation` →
`StoredContextPacket` version 1 lineage remains unchanged and disconnected.
Existing `TaskSession` ownership, cardinality, identity, lookup, persistence,
and replacement decisions remain scoped only to that lineage. No rendered or
accounted JSON becomes a stored packet here.

## Constraints

- `AggregatedContextSections` remains the direct structured source preserved by
  the exact completed JSON renderer; no assembly wrapper or alternative source
  traversal is introduced.
- `canonical_context_json` version 1 remains unchanged and complete; no
  truncation, omission, normalization, re-rendering, byte encoding, or shared
  Markdown/JSON representation is authorized.
- JSON and Markdown representation, estimator, accounting, and budget evidence
  remain independent.
- Existing upstream failures retain their accepted meanings, ordering, bypass,
  and object identities.
- ADR-0009 Markdown accounting behavior and ADR-0013's terminal fail-closed
  response remain unchanged.
- This decision adds no JSON accounting model, estimator, adapter, dependency,
  test, runtime wiring, artifact provisioning, persistence, configuration, CLI
  behavior, retry, fallback, recovery, mutation, model invocation, or lineage
  change.

## Consequences

Positive:

- the next interface decision is local to the exact completed JSON renderer
- future JSON budget evidence must retain one continuous rendering and aggregate
  identity chain
- Markdown accounting and terminal response behavior cannot silently become
  JSON policy or evidence
- recovery and deployment authority remain closed until separately accepted

Negative:

- JSON accounting implementation remains blocked until its exact interface is
  accepted
- no production JSON estimate or JSON budget outcome exists yet
- over-budget JSON response behavior remains unresolved
- runtime composition and bounded recovery remain future work
