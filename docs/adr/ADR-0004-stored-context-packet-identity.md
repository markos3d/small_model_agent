# ADR-0004 — Define Stored Context Packet Identity Before Persistence

## Status

Accepted for stored-context-packet ownership and cardinality only. Packet
identity, lookup, and persistence design remain unresolved.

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

An accepted product decision now selects `TaskSession` ownership and
one-replaceable-packet cardinality. Packet identity, lookup, and the remaining
persistence semantics are still intentionally unresolved.

## Unresolved alternatives

The identity and lookup contract must explicitly select among, or define the
relationship between, these alternatives:

1. A storage-generated opaque packet identity, looked up directly. This still
   requires rules for uniqueness, repeated writes, and association with a task
   or session.
2. A deterministic identity derived from packet content. This still requires a
   canonical byte representation, digest and version rules, collision handling,
   and a decision about whether identical payloads are one stored record.
3. A `TaskSession`-scoped identity, looked up through its accepted owner. The
   identity and lookup evidence still require a separate decision.

Before persistence is designed, the decision must also define what lookup
evidence a caller supplies, the result of a missing lookup, whether the same
payload may be stored more than once, and whether identity survives export,
database rebuild, or session cleanup.

## Ownership and cardinality decision

A persisted stored-context packet is owned by a `TaskSession`. At most one
packet exists for a `TaskSession`; a later successful packet build replaces
that session's packet.

This decision establishes only the packet's owner and one-per-owner
cardinality. It does not select packet identity, lookup evidence, missing-result
behavior, duplicate-payload behavior, export behavior, database-rebuild
behavior, cleanup behavior, or any persistence mechanism.

## Constraints

- SQLite remains the accepted MVP persistence technology for context packets.
- `StoredContextPacket`, `ContextExplanation`, `SerializedContext`, and every
  nested object remain unchanged. Persistence metadata must not be inferred
  from or inserted into that canonical payload.
- The contract identity `canonical_stored_context_packet` version 1 identifies
  the payload format, not an individual stored packet.
- Nested task, repository-artifact, provenance, and candidate identities do not
  establish packet ownership or packet identity.
- Domain and application boundaries must remain independent of SQLite-specific
  objects; an eventual adapter may implement an explicitly accepted port.
- Persistence must preserve deterministic operation with the LLM disabled and
  must not add retrieval, ranking, budgeting, rendering, or model policy.
- Timestamps, lifecycle states, retention, schema shape, and CLI behavior remain
  deferred until identity and lookup semantics are accepted.

## Decision for the current slice

Do not introduce a persistence port, adapter, migration, or CLI behavior. Keep
the version 1 packet as the complete storable payload boundary. Record
`TaskSession` ownership and one replaceable packet per session without selecting
packet identity or lookup semantics and without beginning persistence
implementation.

## Consequences

Positive:

- packet persistence has an explicit `TaskSession` aggregate boundary
- one replaceable packet per session gives future persistence design an explicit
  cardinality
- no accidental task, content-addressing, or deduplication policy is embedded
  in a database schema
- the complete accepted packet contract remains unchanged
- a future persistence design can be tested against explicit ownership and
  cardinality

Negative:

- context packets cannot yet be persisted or retrieved
- packet identity, lookup, timestamps, lifecycle behavior, schema design, and
  context CLI integration remain unresolved
