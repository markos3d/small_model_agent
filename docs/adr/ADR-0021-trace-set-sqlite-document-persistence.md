# ADR-0021 — Persist Trace Sets as Canonical JSON Documents in SQLite

## Status

Accepted for the Phase 5 version 1 trace-set production persistence mechanism
only. Table shape, migration placement, database file and configuration, the
exact adapter contract, and the implementation remain unresolved.

## Context

ADR-0001 assigns traces and benchmark results to SQLite as the accepted MVP
storage technology. ADR-0019 defines the complete version 1 trace-set identity
and storage semantics — one explicitly supplied `run_id` per complete suite
execution, at most one immutable trace set per run ID, identity-preserving
idempotent create, closed `already_exists`, `not_found`,
`storage_unavailable`, and `invalid_stored_evidence` evidence — but
deliberately selects no storage mechanism. The persistence-neutral seam and
its coordinator are implemented: the port exposes only `create` and `get`, and
the coordinator owns canonical validation, conflict judgment, and sanitized
closure without exception text.

ADR-0020 gives one complete version 1 trace set exactly one canonical,
versioned, deterministic JSON byte representation with acceptance-tested
round-trip guarantees. Byte equality is trace-set equality, and the
fail-closed decoder rebuilds one connected trace set whose internal
object-identity links satisfy the existing canonical validators.

Three meaningful mechanism directions were considered:

1. A SQLite document store holding the exact canonical trace-set JSON bytes,
   one row per run ID.
2. A relational decomposition of trace evidence into normalized SQLite tables.
3. A filesystem store holding one canonical document file per run ID.

Relational decomposition is rejected. It would create a second authoritative
representation of evidence the closed version 1 contracts already fix, require
its own equality, ordering, and validation semantics parallel to the accepted
canonical document, and force every read to re-derive the object-identity
links the canonical decoder already re-establishes by construction.

The filesystem store is rejected. ADR-0001 assigns traces to SQLite, atomic
single-key create-and-conflict detection is native to a unique-key insert but
depends on platform-specific rename and partial-write behavior on plain files,
and the repository already carries a disciplined packaged SQLite migration
lineage with contiguous transactional versioning.

## Decision

The production persistence mechanism for user-prompt-only trace sets is a
SQLite document store. One benchmark suite run occupies exactly one row keyed
by its explicit `run_id`, and the authoritative stored value of that row is
the exact `canonical_user_prompt_only_trace_set_json` version 1 byte sequence
for the complete stored trace set. The store persists no second
representation, no decomposed evidence, and no derived columns of authority;
any indexing convenience a later schema slice adds must be reconstructible
from the canonical bytes and can never contradict them.

The mechanism fixes these mapping obligations for the future adapter contract:

- Create serializes the supplied trace set to its canonical bytes and inserts
  them under an unoccupied run ID. For an occupied run ID, byte equality per
  ADR-0020 is the equality judgment: byte-equal canonical content is the
  idempotent-create case and must preserve the seam's identity-based judgment
  by returning the exact supplied object, while byte-different content must
  surface the stored trace set so the coordinator reports closed
  `already_exists` evidence without replacement.
- Lookup reads the stored bytes and must pass them through the existing
  fail-closed `canonical_user_prompt_only_trace_set_json_decoder` version 1.
  Stored bytes that no longer decode canonically, and decoded sets whose
  run ID disagrees with the requested run ID, are invalid stored evidence and
  must surface as closed `invalid_stored_evidence`, never as
  `storage_unavailable` and never as a silently repaired object. The exact
  port-level mechanics for surfacing an undecodable document across the
  unchanged seam are resolved by the adapter-contract slice.
- Stored rows are immutable: the mechanism grants no update, upsert, delete,
  rewrite, re-encoding, reformatting, or compression authority over stored
  canonical bytes.
- Sanitized closure remains coordinator-owned. No SQLite error text, path,
  or host detail crosses the seam.

## Constraints

- The ADR-0019 seam semantics remain unchanged: immutable create,
  `already_exists`, lookup, `not_found`, `storage_unavailable`, and
  `invalid_stored_evidence` with closed sanitized failures and no exception
  text.
- `canonical_user_prompt_only_trace_set_json` version 1 remains the single
  deterministic byte representation; this mechanism introduces no alternate
  serialization and never stores noncanonical bytes.
- Only complete version 1 trace sets cross the storage seam; partial
  collections and derived projections are never persisted.
- `run_id` is the sole storage key; no surrogate, content-derived, or
  timestamp identity is added.
- The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity remains fixed by
  the closed document contract and gains no storage-level representation.
- This decision adds no schema, table name, DDL, migration, migration-lineage
  or database-file placement, configuration, adapter, code, test, runtime
  wiring, timestamp, lifecycle, retention, cleanup, retry, recovery, report,
  or CLI behavior.

## Consequences

Positive:

- idempotent-create and conflict judgments are exact byte comparisons backed
  by the accepted round-trip guarantee
- every read re-validates stored evidence through the existing fail-closed
  decoder, so corrupted or foreign bytes surface as closed evidence
- one authoritative representation serves serialization, storage, and
  equality without a parallel relational contract
- the future adapter surface stays as narrow as the existing seam

Negative:

- per-task queries inside a stored run require decoding the complete document
- complete documents cost more storage than normalized rows
- surfacing undecodable stored documents as `invalid_stored_evidence` still
  requires an explicit adapter-contract decision against the unchanged seam
- trace sets remain unpersistable in production until the schema and adapter
  slices are separately accepted and implemented
