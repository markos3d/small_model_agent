# ADR-0004 — Define Stored Context Packet Identity Before Persistence

## Status

Accepted for stored-context-packet ownership, cardinality, identity, and lookup
evidence only. Missing-result behavior and persistence design remain unresolved.

## Context

The accepted MVP storage architecture assigns context packets to SQLite. The
completed `canonical_stored_context_packet` version 1 contract defines only a
closed immutable payload containing the exact completed `ContextExplanation`.
It intentionally contains no persistence identifier, owner, timestamp,
lifecycle state, or storage metadata.

The working-memory architecture says that a task session may retain a context
packet id, but it does not define that id. Existing task, session, repository,
artifact, and contract identities therefore cannot be adopted as a packet
identity merely from that earlier architecture.

Accepted product decisions select `TaskSession` ownership,
one-replaceable-packet cardinality, and the owning `TaskSession.id` as both the
packet identity and the evidence supplied for lookup. The remaining persistence
semantics are still intentionally unresolved.

## Rejected identity alternatives

The accepted identity and lookup decision rejects these alternatives:

1. A storage-generated opaque packet identity separate from the owning session.
2. A deterministic identity derived from packet content.

The result of a missing lookup, whether the same payload may be stored more than
once, and behavior across export, database rebuild, or session cleanup remain
unresolved.

## Ownership, cardinality, identity, and lookup-evidence decision

A persisted stored-context packet is owned by a `TaskSession`. At most one
packet exists for a `TaskSession`; a later successful packet build replaces
that session's packet. The packet has no separate packet identifier:
`TaskSession.id` identifies it, and a caller supplies that session id to look it
up.

This decision does not select missing-result behavior, duplicate-payload
behavior, export behavior, database-rebuild behavior, cleanup behavior, or any
persistence mechanism.

## Constraints

- SQLite remains the accepted MVP persistence technology for context packets.
- `StoredContextPacket`, `ContextExplanation`, `SerializedContext`, and every
  nested object remain unchanged. Persistence metadata must not be inferred
  from or inserted into that canonical payload.
- The contract identity `canonical_stored_context_packet` version 1 identifies
  the payload format, not an individual stored packet.
- Nested task, repository-artifact, provenance, and candidate identities do not
  establish packet ownership or packet identity. Only the owning
  `TaskSession.id` does.
- Domain and application boundaries must remain independent of SQLite-specific
  objects; an eventual adapter may implement an explicitly accepted port.
- Persistence must preserve deterministic operation with the LLM disabled and
  must not add retrieval, ranking, budgeting, rendering, or model policy.
- Missing-result behavior, timestamps, lifecycle states, retention, schema
  shape, and CLI behavior remain deferred.

## Decision for the current slice

Do not introduce a persistence port, adapter, migration, or CLI behavior. Keep
the version 1 packet as the complete storable payload boundary. Record the
owning `TaskSession.id` as the packet identity and lookup evidence without
beginning persistence implementation.

## Consequences

Positive:

- packet persistence has an explicit `TaskSession` aggregate boundary
- one replaceable packet per session gives future persistence design an explicit
  cardinality
- packet identity and lookup evidence require no identifier separate from the
  owning session id
- no accidental task, content-addressing, or deduplication policy is embedded
  in a database schema
- the complete accepted packet contract remains unchanged
- a future persistence design can be tested against explicit ownership and
  cardinality

Negative:

- context packets cannot yet be persisted or retrieved
- missing-result, duplicate-payload, timestamps, lifecycle behavior, schema
  design, and context CLI integration remain unresolved
