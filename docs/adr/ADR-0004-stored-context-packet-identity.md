# ADR-0004 — Define Stored Context Packet Identity Before Persistence

## Status

Open. Stored-context-packet persistence is blocked on this decision.

## Context

The accepted MVP storage architecture assigns context packets to SQLite. The
completed `canonical_stored_context_packet` version 1 contract defines only a
closed immutable payload containing the exact completed `ContextExplanation`.
It intentionally contains no persistence identifier, owner, timestamp,
lifecycle state, or storage metadata.

The working-memory architecture says that a task session may retain a context
packet id, but it does not define that id or establish whether a packet belongs
to a task, a session, both, or neither. Existing task, session, repository,
artifact, and contract identities therefore cannot be adopted as a packet
identity without adding unaccepted cardinality and ownership semantics.

A persistence port, SQLite schema, or lookup API would have to choose those
semantics implicitly. The accepted architecture does not provide enough
information to make that choice.

## Unresolved alternatives

The identity and lookup contract must explicitly select among, or define the
relationship between, these alternatives:

1. A storage-generated opaque packet identity, looked up directly. This still
   requires rules for uniqueness, repeated writes, and association with a task
   or session.
2. A deterministic identity derived from packet content. This still requires a
   canonical byte representation, digest and version rules, collision handling,
   and a decision about whether identical payloads are one stored record.
3. A task- or session-scoped identity, looked up through its owner. This still
   requires a canonical owner, one-versus-many cardinality, replacement or
   history behavior, and a definition of the current packet if several exist.

Before persistence is designed, the decision must also define what lookup
evidence a caller supplies, the result of a missing lookup, whether the same
payload may be stored more than once, and whether identity survives export,
database rebuild, or session cleanup.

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
the version 1 packet as the complete storable payload boundary and require a
follow-up architecture decision to select packet identity and lookup semantics
before implementation begins.

## Consequences

Positive:

- no accidental task, session, content-addressing, or deduplication policy is
  embedded in a database schema
- the complete accepted packet contract remains unchanged
- a future persistence implementation can be tested against explicit identity
  and lookup behavior

Negative:

- context packets cannot yet be persisted or retrieved
- timestamps, lifecycle behavior, schema design, and context CLI integration
  remain blocked behind the identity decision
