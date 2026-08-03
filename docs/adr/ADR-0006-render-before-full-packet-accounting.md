# ADR-0006 — Render Before Full-Packet Accounting

## Status

Accepted for post-aggregation sequencing only. Renderer and full-packet
accounting interfaces remain unresolved.

## Context

ADR-0005 establishes `AggregatedContextSections` as the terminal canonical
structured source for a future renderer. The aggregate preserves seven ordered
section objects and their complete source chain, but it contains no rendered
representation.

The existing token evidence has narrower meanings. Section-budget allocation
reserves capacities before section construction, while repository estimates
account for selected repository content. Neither includes future headings,
labels, separators, escaping, whitespace, empty-section representation, or
other format-specific material. Summing those values therefore cannot establish
the token cost or budget fit of a complete rendered context.

The accepted architecture requires human-readable Markdown and machine-readable
JSON eventually, but neither exact representation is specified. Accounting
before one of those representations is accepted would necessarily invent the
bytes or text being measured.

## Decision

Rendering precedes full-packet token accounting.

A future full-packet accounting contract must consume the complete output of
one explicitly accepted renderer. Its evidence must retain that exact rendered
output and the renderer's complete `AggregatedContextSections` source. It must
account for the entire representation, including all format material selected
by that renderer, rather than summing section allocations or existing
repository-input estimates.

Accounting is representation-specific. Evidence for one rendered format does
not establish the token cost or budget fit of another format. The architecture
does not designate Markdown, JSON, or either one's encoding as the canonical
accounting representation in this decision.

No renderer or accounting module is introduced until its complete interface is
accepted. In particular, this decision does not select:

- renderer or accounting identity and version
- renderer output type, encoding, or byte/text boundary
- headings, labels, escaping, separators, whitespace, or empty-section behavior
- token-estimator interface, identity, or model relationship
- behavior when a complete rendered representation exceeds its context maximum
- whether human and machine outputs share an internal implementation

Existing upstream failures must continue to pass through by identity at any
future consumer seam.

## Constraints

- `AggregatedContextSections` remains the direct structured source for every
  future renderer and must be preserved as source evidence.
- No behavior-free context-assembly wrapper may be inserted between the
  aggregate and a renderer.
- Existing section allocations, repository estimates, and remaining-capacity
  values retain their current meanings and must not be relabeled as
  full-packet accounting.
- `SerializedContext`, `ContextExplanation`, and `StoredContextPacket` version 1
  remain separate, unchanged, and pre-aggregation.
- Existing `TaskSession` ownership, cardinality, identity, and lookup decisions
  remain scoped only to the existing stored-packet contract.
- This decision adds no rendering, token behavior, persistence, model
  invocation, explanation integration, or CLI behavior.

## Consequences

Positive:

- full-packet budget evidence will measure the complete representation actually
  produced
- format overhead cannot disappear behind section allocations or repository
  estimates
- Markdown and JSON cannot silently borrow one another's accounting evidence
- current contracts and their established meanings remain unchanged

Negative:

- no full-packet accounting implementation can begin until an exact renderer
  interface is accepted
- behavior for an over-budget rendered result remains unresolved
- canonical human and machine representations remain unresolved
