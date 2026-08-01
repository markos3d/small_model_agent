# ADR-0004 — Define Stored Context Packet Identity Before Persistence

## Status

Accepted for stored-context-packet ownership, cardinality, identity, lookup
evidence, and the write-only application persistence boundary. Missing-result
behavior and production persistence design remain unresolved.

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

## Write-only application persistence decision

Define a write-only application port with `replace(session_id, packet) -> None`
and a narrow coordinator around it. The coordinator calls the port only for a
successfully built `StoredContextPacket`, using the owning `TaskSession.id` as
the session id. A successful call returns the exact same packet object. An
existing upstream packet-build failure passes through by identity without a
port call.

A narrow application use case accepts the owning session id and existing
explanation result, delegates packet construction to the accepted deterministic
builder, and passes that result to the coordinator unchanged.

A later successful call for the same session replaces the prior packet. This
slice defines no read operation, production adapter, schema, migration,
persistence-failure translation, recovery policy, or CLI behavior.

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
- production adapters can implement a narrow write contract without coupling
  application code to a storage mechanism

Negative:

- context packets cannot yet be persisted by a production adapter or retrieved
- missing-result, duplicate-payload, timestamps, lifecycle behavior, schema
  design, persistence failure handling, and context CLI integration remain
  unresolved
