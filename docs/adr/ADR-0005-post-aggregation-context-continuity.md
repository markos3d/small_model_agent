# ADR-0005 — Preserve Post-Aggregation Context Continuity

## Status

Accepted for the post-aggregation source, assembly seam, and packet distinction.
Canonical human and machine rendering remain unresolved.

## Context

`canonical_context_sections` version 1 is the first contract that exposes all
seven canonical structured context sections together. Its
`AggregatedContextSections` result preserves the terminal
`SerializedApprovedPatternsSection`, the exact seven existing section objects,
their canonical order, and their one shared nested source chain.

Earlier Phase 4 contracts form a separate lineage:

- `SerializedContext` wraps the repository-derived output-contract section
  before the task, mandatory-rules, architecture, and approved-pattern sections
  are added
- `ContextExplanation` wraps that exact `SerializedContext`
- `StoredContextPacket` version 1 wraps that exact `ContextExplanation`

Those contracts remain valid closed evidence and storage-payload contracts, but
their names do not establish continuity from the later section aggregate. The
accepted architecture does not permit inserting the aggregate into that lineage
or treating the stored payload as a rendered, complete seven-section packet.

Introducing another structured assembly object that only wraps
`AggregatedContextSections` would add an interface without adding behavior. It
would also leave the meanings of rendering, packet bytes, full-packet token
accounting, and persistence unresolved.

## Decision

`AggregatedContextSections` is the terminal canonical structured source for any
future context renderer. A renderer must consume the complete successful
aggregate directly and preserve it as its source evidence. No intermediate
context-assembly wrapper is required unless a later accepted contract adds
independently validated behavior that the aggregate does not own.

The following concepts remain distinct:

1. `AggregatedContextSections` is an ordered structured source. It is not a
   rendered or persisted context packet.
2. `SerializedContext`, `ContextExplanation`, and `StoredContextPacket` version
   1 remain their existing pre-aggregation evidence and storage-payload lineage.
   They are not consumers of `AggregatedContextSections` and are not rewritten,
   superseded, or connected by this decision.
3. A future rendered context is a separate presentation derived from the exact
   aggregate. Its representation, identity, output type, escaping, whitespace,
   heading, empty-section, and token-accounting rules are not selected here.
4. The accepted `TaskSession` ownership, one-replaceable-packet cardinality,
   identity, and lookup decisions apply only to the existing
   `StoredContextPacket` version 1 persistence contract. They are not inferred
   for a future rendered context or any future stored representation.

Existing upstream failures must continue to pass through by identity at any
future consumer seam. This decision adds no token estimation, allocation, or
selection; validity-date behavior; pattern source loading; approval rationale;
rendering; packet construction; persistence; mutation; model invocation; or CLI
behavior.

## Consequences

Positive:

- a future renderer has one explicit successful structured source
- source-chain continuity cannot be invented through the older explanation or
  stored-packet contracts
- no shallow assembly module is added around an already complete aggregate
- existing stored-packet ownership and persistence interfaces remain unchanged

Negative:

- no rendered context packet can be implemented until its exact rendering and
  full-packet accounting interface is accepted
- the older stored payload does not yet store or expose the seven-section
  aggregate
- persistence, explanation, and CLI integration for a future rendered context
  remain unresolved
