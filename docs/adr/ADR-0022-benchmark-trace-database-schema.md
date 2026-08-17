# ADR-0022 — Benchmark Trace Database Schema and Migration Placement

## Status

Accepted for the Phase 5 version 1 trace-set document-store schema and its
migration placement only. Database file location and name, configuration, the
exact adapter contract (including undecodable-document port mechanics),
initializer wiring, packaging, diagnostics coverage, and the implementation
remain unresolved.

## Context

ADR-0021 fixes the production persistence mechanism for user-prompt-only
trace sets: a SQLite document store with exactly one immutable row per
`run_id` whose authoritative stored value is the exact
`canonical_user_prompt_only_trace_set_json` version 1 byte sequence, byte
equality as the idempotent-create and `already_exists` judgment, and every
lookup re-validated through the existing fail-closed decoder. It deliberately
defers the table shape and where its migration lives.

The repository carries exactly one packaged contiguous SQLite migration
lineage, `smc.adapters.persistence.migrations` versions 1 through 4, owned by
the repository-intelligence artifact index at the configured `.smc/smc.db`.
That database is a rebuildable projection of repository scans: completed
scans can be discarded, re-analysis rewrites the active fingerprint state,
and the SQLite diagnostics demand one exact current schema version over a
fixed expected-table set.

Three schema placements were considered:

1. Join the existing lineage as migration version 5, placing the trace-set
   table inside `.smc/smc.db`.
2. Open a separately versioned benchmark-scoped SQLite database with its own
   packaged contiguous migration lineage, holding only benchmark trace
   evidence.
3. A single generic multi-baseline document table with a baseline or
   document-identity discriminator column.

Joining the existing lineage is rejected. The artifact index is a
rebuildable cache with discard-and-re-scan semantics, while stored trace sets
are immutable benchmark evidence with an explicit no-update, no-delete
contract; sharing one file makes "delete `.smc/smc.db` and re-analyze"
destroy completed benchmark runs. The index diagnostics enforce exact
schema-version equality, so every repository-intelligence workspace would be
forced through benchmark schema migrations and every benchmark deployment
through index migrations. The domain vocabulary already fixes that the
trace-set document store is not the repository index.

The generic multi-baseline table is rejected as speculative. Only the
`user_prompt_only` trace-set contracts exist; a discriminator column would
carry values no closed version 1 contract defines, and ADR-0021 forbids
derived columns of authority. Future baselines receive their own decision
slices.

## Decision

The trace-set document store opens a new, separately versioned,
benchmark-scoped SQLite database — the benchmark trace database — with its
own packaged contiguous migration lineage in
`smc.adapters.persistence.benchmark_migrations`, beginning at version 1 and
following the existing lineage discipline exactly: numbered `.sql` resources,
transactional application, contiguous `schema_version` bookkeeping, and each
migration recording its own version. The existing artifact-index lineage
remains at versions 1 through 4 and never carries benchmark tables.

Migration version 1 of the benchmark trace database,
`001_user_prompt_only_trace_sets.sql`, is fixed as exactly:

```sql
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT OR IGNORE INTO schema_version(version) VALUES (1);

CREATE TABLE IF NOT EXISTS user_prompt_only_trace_sets (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0)
) STRICT, WITHOUT ROWID;
```

The column set is closed at exactly `run_id` and `document`:

- `run_id` is the sole storage key. `PRIMARY KEY` provides the native
  unique-key insert conflict detection ADR-0021 relies on, `WITHOUT ROWID`
  removes the implicit rowid so no surrogate identity exists, and the
  non-empty `CHECK` is a storage floor, not an authority: full run-ID
  validation remains with the seam and the decoder.
- `document` holds the exact `canonical_user_prompt_only_trace_set_json`
  version 1 byte sequence. The type is `BLOB`, never `TEXT`: SQLite stores
  `TEXT` in the database encoding and would re-encode the canonical bytes,
  while `BLOB` values are stored and returned verbatim, preserving the byte
  equality that is the stored equality judgment. `STRICT` rejects any value
  that is not a `BLOB` instead of coercing it.
- No timestamp, baseline, status, size, digest, or other derived column
  exists; the `schema_version.applied_at` value is migration bookkeeping,
  not trace evidence. No secondary index, foreign key, trigger, or view is
  created, and the migration carries no `PRAGMA`: the schema declares no
  foreign keys, and connection behavior belongs to the deferred adapter
  contract.

## Constraints

- The ADR-0019 seam semantics and the ADR-0021 mechanism obligations remain
  unchanged; this decision only shapes their storage.
- Stored rows remain immutable: the schema grants no update, upsert, delete,
  rewrite, re-encoding, reformatting, or compression path, and no later
  migration of this lineage may alter or move stored `document` bytes.
- Any later benchmark-lineage migration adding indexing convenience must be
  reconstructible from the canonical bytes and can never contradict them.
- The benchmark trace database never joins, renumbers, or shares the
  artifact-index migration lineage, and the artifact-index database never
  gains benchmark tables.
- The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity remains fixed
  inside the closed document contract and gains no column.
- This decision adds no code: database file location and name, configuration,
  the adapter contract including undecodable-document port mechanics,
  initializer and CLI wiring, packaging force-includes, diagnostics,
  timestamps, lifecycle, retention, cleanup, retry, recovery, report, and CLI
  behavior remain future slices.

## Consequences

Positive:

- immutable benchmark evidence cannot be destroyed by resetting or
  re-migrating the rebuildable repository index
- the two lineages version independently, so neither deployment forces
  schema lockstep on the other
- `STRICT`, `BLOB`, and `WITHOUT ROWID` make the stored value byte-faithful
  by construction, keeping ADR-0020 byte equality exact
- the two-column shape leaves the future adapter nothing to map except
  insert-or-conflict and single-row lookup

Negative:

- a second database file and migration lineage must be initialized,
  configured, and diagnosed separately
- `STRICT` tables require SQLite 3.37 or newer, a floor the bundled Python
  3.12 runtime already satisfies
- per-baseline tables mean each future baseline needs its own schema slice
- trace sets remain unpersistable in production until the adapter-contract
  and implementation slices land
