# ADR-0050 — Contextual Trace Database Schema and Storage

## Status

Accepted for additive Phase 5 persistence of the three ADR-0049 contextual trace
documents. This decision allocates benchmark SQLite schema version 4 and fixes the
persistence-neutral storage seam. It adds no CLI, scoring, report, model, or network
behavior.

## Context

ADR-0049 defines three different canonical document identities over one shared contextual
trace family. Their common invocation and runtime evidence does not make their input
authorities interchangeable: AGENTS.md, a curator manifest with exact selected files, and
an SMC plan with complete Phase 4 accounting each have a mandatory closed shape. The
decoder returns typed immutable persisted evidence rather than inventing operational loader
paths to reconstruct a live preparation graph.

The benchmark trace database is already a forward-only immutable document store at schema
version 3. Its version 1 `user_prompt_only_trace_sets` table and version 2–3 human evidence
tables are closed and must remain byte-for-byte and schema-shape unchanged. ADR-0022
rejected a generic multi-baseline table when only user-prompt-only evidence existed and
required each later baseline to receive its own schema decision.

The contextual documents can now be stored either in one discriminated table or in one
table per document identity. A discriminated table needs a baseline/document-identity
column and composite key, and every read must prove that the discriminator, document
identity, and decoded evidence agree. Separate tables make the document identity an
adapter-owned table invariant and retain the existing two-column immutable-document shape.

The old object-returning user-prompt-only storage port cannot be reused. Contextual decoders
deliberately do not reconstruct live trace sets, so returning such an object would falsify
lineage. The accepted immutable representation crossing the contextual persistence seam is
the canonical document byte sequence.

## Decision

### Schema version 4

Advance only the separately versioned benchmark trace database from schema version 3 to
version 4. Add packaged forward migration `004_contextual_trace_sets.sql` with exactly:

```sql
INSERT INTO schema_version(version) VALUES (4);

CREATE TABLE agents_md_trace_sets (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0)
) STRICT, WITHOUT ROWID;

CREATE TABLE manually_selected_files_trace_sets (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0)
) STRICT, WITHOUT ROWID;

CREATE TABLE smc_context_packet_trace_sets (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0)
) STRICT, WITHOUT ROWID;
```

Each table owns exactly one ADR-0049 identity of the same baseline name. `run_id` is the
sole key within that baseline; the same explicit run ID may exist independently in another
baseline table. `document` is the exact canonical UTF-8 byte sequence. `BLOB`, `STRICT`,
and `WITHOUT ROWID` preserve byte equality, reject coercion, and introduce no surrogate
identity. No baseline, document identity, timestamp, status, size, digest, model, score, or
other derived column exists. No index, trigger, view, foreign key, update, upsert, or delete
path is added.

Migration 4 never alters or reads the existing schema-version-1–3 tables. Configuration
schema version 1 and the configured benchmark database location remain unchanged. The
packaging force-include gains only the new migration, and existing benchmark diagnostics
advance their exact supported version to 4 and add the three tables to the closed expected
table set without adding or renaming checks.

### Persistence-neutral seam

Add one contextual document-storage port:

```text
create(baseline_identity, run_id, document_bytes) -> bytes | None
get(baseline_identity, run_id) -> bytes | None
```

`baseline_identity` accepts exactly `agents_md`, `manually_selected_files`, or
`smc_context_packet`; `user_prompt_only` is rejected before storage access. On `create`,
`None` means a fresh insert and returned bytes mean an occupied key. On `get`, `None` means
absence. Returned bytes are always the exact stored bytes. One bare, argument-free
contextual invalid-stored-evidence marker carries no bytes, identifiers, paths, decoder
evidence, SQLite detail, or exception text and is reserved for a present non-BLOB value.
All operational exceptions remain ordinary exceptions.

The SQLite adapter maps the closed baseline identity to one fixed table name, uses only
parameterized plain inserts and primary-key reads, and never accepts a caller-provided table
identifier. A unique-key conflict causes one read of the occupied row. It performs no JSON
parsing or semantic judgment; the application coordinator owns canonical codecs and
sanitized closure.

### Application storage semantics

One additive `canonical_contextual_trace_storage` version 1 coordinator accepts a live
canonical contextual trace set for create and an explicit contextual baseline plus validated
run ID for lookup.

For create, the coordinator validates and serializes the live trace set through its exact
ADR-0049 identity before calling the port. A fresh insert returns `stored` retaining that
exact source trace set. Byte-equal occupied content is idempotent and also returns `stored`.
Byte-different occupied content is decoded under the requested baseline first: invalid,
wrong-baseline, or run-ID-mismatched bytes return `invalid_stored_evidence`; valid different
bytes return `already_exists`. No row is replaced.

For get, absent content returns `not_found`. Present bytes are decoded under the explicitly
requested baseline. Exact canonical bytes whose decoded baseline and run ID match return
`found` with the ADR-0049 typed immutable decoded evidence projection and exact document
bytes. Any malformed, noncanonical, wrong-identity, wrong-baseline, or run-ID-mismatched
content returns `invalid_stored_evidence`. Port/adapter operational failures return
`storage_unavailable`.

Every terminal failure contains only the storage identity, closed outcome, closed reason,
requested contextual baseline, and validated run ID. It contains no document or rejected
bytes, prompt, model output, context, plan, manifest, selected content, scan, score, path,
adapter, exception, host, or SQLite evidence.

## Constraints

- Existing `user_prompt_only` documents, tables, ports, coordinators, completed sheets,
  scorer provenance, and legacy unattributed submissions remain unchanged.
- Schema versions 1–3 remain immutable history; version 4 is additive and forward-only.
- The artifact-index database and its independent schema version remain unchanged.
- Configuration schema version 1, exit codes 1–14, `smc init`, `smc doctor`, and every
  current CLI output remain stable except that existing initialization/diagnostics apply and
  recognize benchmark migration 4.
- The immutable model identity remains exactly `unsloth/Qwen3.8-27B-NVFP4` at revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`; storage adds no alternate model identity.
- This decision grants no evidence correction, update, deletion, retention, timestamp,
  retry, cleanup, scoring, human-sheet, report, CLI-run, model execution, or network
  authority.

## Consequences

Positive:

- each canonical document identity has a schema-level home with no nullable or optional
  cross-baseline fields
- decoded storage results preserve accepted immutable evidence without fabricated loader
  paths or live preparation objects
- same-run comparisons may use the same run ID in separate baseline namespaces
- migration 4 leaves every existing immutable row and foreign-key relationship untouched

Negative:

- the adapter owns a fixed three-way table mapping and schema diagnostics gain three tables
- shared storage behavior requires tests across all three tables and decoders
- later baseline identities require another explicit schema decision
- contextual evidence is not CLI-runnable or scoreable merely because it is persistable
