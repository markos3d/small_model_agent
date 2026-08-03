# ADR-0007 — Specify the Markdown Renderer First

## Status

Accepted for renderer specification order only. The Markdown renderer interface
and every renderer implementation remain unresolved.

## Context

ADR-0005 establishes `AggregatedContextSections` as the direct, terminal
structured source for every future renderer. ADR-0006 requires one exact
renderer to be accepted and completed before representation-specific
full-packet token accounting can be defined.

The accepted Context Builder architecture eventually requires both a
human-readable Markdown representation and a machine-readable JSON
representation. It currently provides only a conceptual Markdown packet
outline. That outline identifies headings and their relationship to the seven
canonical section allocations, but it does not specify how any structured item
is rendered or settle renderer identity, output type, encoding, escaping,
whitespace, separators, or empty-section behavior. It is therefore not an exact
renderer interface.

Attempting to specify Markdown and JSON together would couple two
representation-specific interfaces before either one's behavior is known. It
would also risk treating one representation as evidence for the other, contrary
to ADR-0006.

## Decision

The first exact renderer interface to be specified will be the human-readable
Markdown representation.

This is a specification-order decision, not a renderer interface. No renderer
module, model, identity, version, output value, encoding, heading text, item
projection, escaping rule, whitespace rule, separator, or empty-section
behavior is accepted here. The existing packet outline remains conceptual until
those behaviors are accepted explicitly.

The future Markdown renderer must consume one complete successful
`AggregatedContextSections` directly, preserve that exact aggregate as source
evidence, and pass existing upstream failures through by identity. It must not
connect the aggregate to the existing `SerializedContext` →
`ContextExplanation` → `StoredContextPacket` version 1 lineage.

The JSON representation remains a separate future renderer interface. This
decision neither derives JSON from Markdown nor requires the two renderers to
share an implementation, output model, encoding, or accounting evidence.

Only after the exact Markdown renderer interface is accepted and implemented
may Markdown full-packet accounting be specified under ADR-0006. Completing the
Markdown renderer or its accounting will not establish JSON rendering or JSON
budget fit.

## Constraints

- `AggregatedContextSections` remains the direct source for every renderer; no
  behavior-free assembly wrapper is introduced.
- Existing section allocations, repository-input estimates, and
  remaining-capacity values retain their current narrower meanings.
- `SerializedContext`, `ContextExplanation`, and `StoredContextPacket` version 1
  remain separate, unchanged, and pre-aggregation.
- Existing `TaskSession` ownership, cardinality, identity, and lookup decisions
  remain scoped only to the existing stored-packet contract.
- Markdown renderer identity and version, output type, encoding or byte/text
  boundary, exact representation, and accounting interface remain unresolved.
- This decision adds no rendering, packet bytes, token behavior, persistence,
  explanation integration, model invocation, or CLI behavior.

## Consequences

Positive:

- the next interface-design slice has one representation to specify exactly
- human and machine representations cannot silently acquire shared behavior or
  accounting evidence
- no premature renderer seam or behavior-free wrapper is added

Negative:

- renderer implementation and full-packet accounting remain blocked until the
  exact Markdown interface is accepted
- JSON specification and implementation remain future work
