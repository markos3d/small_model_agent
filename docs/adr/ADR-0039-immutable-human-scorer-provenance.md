# ADR-0039 — Immutable Human-Scorer Identity and Provenance

## Status

Accepted for Phase 5 durable human-scorer identity, immutable provenance binding,
atomic authenticated submission, persistence, lookup, and separate CLI reporting.
Implementation is the next slice.

## Context

ADR-0038 authenticates one issuer-scoped local principal before a separate completed-
sheet submission and retains the principal-to-sheet binding in memory only. Existing
version 1 completed sheets remain owned solely by run ID and every existing report,
aggregation, comparison, and comparison-report contract deliberately excludes scorer
identity. Durable provenance must survive process exit without changing those closed
documents or permitting post-hoc attribution.

Embedding identity in the version 1 scoring-sheet bytes is rejected because it changes
their canonical representation and byte equality. Adding issuer and principal columns to
the completed-sheet table is rejected because it changes that table's authority and
cannot represent pre-existing unattributed rows honestly. A mutable scorer table is
rejected because no profile, display name, role, lifecycle, or identity-management
authority exists. A post-submission attach operation is rejected because it permits an
unattributed interval and cannot prove the attacher was the principal who made the
already persisted judgments.

## Decision

### Identity, ownership, and canonical representation

The benchmark domain owns one `canonical_human_scorer_identity` version 1 value derived
only from a successful ADR-0038 authenticated principal. It contains exactly its format
identity, `issuer_id`, and `principal_id`, copied unchanged from that principal. The pair
is the scorer identity; no UUID, display name, email, operating-system account, digest,
proof, role, group, timestamp, or mutable profile is added. Derivation retains the
authenticated principal by identity in memory for validation but the authentication
evidence itself is not persisted.

The completed sheet remains identified and owned solely by `run_id`. Scorer provenance
is a separately identified immutable binding,
`canonical_user_prompt_only_human_scorer_provenance` version 1, also keyed by that exact
run ID. Its canonical compact ASCII-escaped UTF-8 JSON document contains, in fixed order,
only its format identity, `run_id`, and nested canonical scorer identity, with compact
separators and one terminal LF. It never embeds or digests the completed sheet, trace,
rubric judgments, authentication proof, registry evidence, or host evidence. The binding
means that one scorer identity is responsible for the complete accepted sheet and every
one of its task-level six-rubric judgments.

### Persistence, keys, idempotency, and conflicts

The authoritative representation is the exact canonical provenance JSON bytes in a new
benchmark migration version 3 table:

```sql
CREATE TABLE user_prompt_only_human_scorer_provenance (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0),
    FOREIGN KEY (run_id)
        REFERENCES user_prompt_only_completed_human_scoring_sheets(run_id)
        ON UPDATE RESTRICT ON DELETE RESTRICT
) STRICT, WITHOUT ROWID;
```

`run_id` is simultaneously the binding key and foreign key; there is at most one scorer
binding for one completed sheet. No surrogate key, scorer table, secondary index,
timestamp, update, upsert, delete, replacement, or correction statement exists.

A new joint persistence port and SQLite adapter own atomic creation of the existing exact
completed-sheet bytes and new exact provenance bytes in one transaction. The application
coordinator still owns canonical validation and sanitized closure. A vacant run creates
both rows or neither. When both rows already contain byte-identical values, creation is
idempotent and returns the exact supplied domain values. Any different sheet bytes,
different provenance bytes, or partially occupied state is a closed `already_exists`
conflict and never fills, replaces, or repairs either row. In particular, an existing
completed sheet without provenance remains permanently unattributed through this
contract; authenticated submission cannot attach identity afterward.

The adapter performs exact inserts and reads only. SQLite, filesystem, constraint, and
transaction details remain ordinary exceptions sanitized by the coordinator. Present
bytes that do not decode canonically, whose run ID disagrees with the key, or whose
scorer identity is invalid raise one bare seam marker and become
`invalid_stored_evidence`. Authentication failure occurs before the transaction and
therefore prevents both writes. Ingestion and authoritative trace verification occur
before construction; the joint coordinator re-verifies immediately before the atomic
write.

### Existing evidence and lookup

Migration version 3 creates an empty provenance table and never backfills. Every existing
completed sheet is valid and explicitly unattributed. Existing completed-sheet lookup,
submission, human-only reporting, exact aggregation, comparison, and comparison-reporting
semantics and output remain unchanged. They neither require, infer, display, group,
filter, compare, nor fail because provenance is absent.

A separate provenance storage coordinator validates an explicit run ID, retrieves the
provenance bytes once, decodes them canonically, and retrieves the existing completed
sheet through its authoritative coordinator once. Absence is closed `not_found`, whether
the run or only its provenance is absent. Corrupt, mismatched, or orphaned provenance is
`invalid_stored_evidence`; operational failure is `storage_unavailable`. A found result
retains the reconstructed provenance and completed sheet by identity. It returns no
authentication credential or proof evidence.

### Composition, CLI, migration, packaging, and diagnostics

The ADR-0038 authenticated command is rewired in Slice 35 to the atomic coordinator. Its
existing safe success fields remain unchanged; authentication and persistence failures
remain sanitized and never display issuer or principal values. The legacy
`submit-scoring-sheet` command remains available and continues to create an unattributed
version 1 completed sheet exactly as before.

One new read-only command exposes durable provenance without changing any existing
output:

```bash
smc benchmark report-scorer-provenance [PATH] --run-id RUN_ID [--format human|json]
```

On success it reports only the provenance identity, run ID, canonical scorer-identity
identity, issuer ID, and principal ID. On failure it reports only the command, failed
status, stable contract, outcome, reason, and explicit run ID. It emits no sheet content,
scores, task IDs, suite evidence, proof or registry path, proof bytes or digest, registry
content, database path, SQLite detail, adapter detail, host detail, or exception text.
The command receives its own closed failure exit code.

The existing `storage.benchmark_traces_path` remains authoritative; no configuration
field is added. The composition root uses the existing non-creating database precondition
and constructs the joint and lookup adapters over that path. Benchmark migration version
3 is packaged explicitly. Benchmark diagnostics advance their supported schema version
to 3 and add `user_prompt_only_human_scorer_provenance` to the exact expected-table set;
no new diagnostic check or credential inspection is added. `smc init` applies the
forward-only migration and never modifies existing sheet bytes.

## Constraints

- ADR-0019 through ADR-0038 remain unchanged, including the exact immutable model-weights
  identity `unsloth/Qwen3.8-27B-NVFP4` at Hugging Face Git revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`.
- Existing version 1 scoring-sheet, ingestion, completed-sheet storage, submission,
  report, aggregation, comparison, and comparison-report identities and outputs remain
  byte- and semantics-unchanged.
- Tests use deterministic authentication doubles, temporary proof and registry files,
  and temporary SQLite databases; no model execution or real network access occurs.
- No timestamp, lifecycle, retention, correction, replacement, correction time,
  threshold, pass/fail judgment, ranking, significance, or automated-retrieval
  combination is introduced.

## Consequences

Authenticated submission gains durable, immutable, issuer-scoped responsibility without
turning credentials into benchmark evidence or reopening version 1 documents. Atomicity
prevents both unattributed intervals and provenance attached to a failed sheet write.
Legacy sheets stay usable but cannot be retroactively attributed; rescoring under a new
run ID is required when durable provenance is needed. Existing reports intentionally do
not reveal scorer identity, so consumers must invoke the separate provenance report.
