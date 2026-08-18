# ADR-0031 — Completed Human Scoring Sheet Persistence

## Status

Accepted for Phase 5 version 1 persistence of one accepted
`canonical_user_prompt_only_completed_human_scoring_sheet` per stored
`user_prompt_only` benchmark suite run. Filesystem loading, CLI behavior,
authentication, scorer identity, timestamps, lifecycle, retention, aggregation,
correction time, report generation, and every combination with automated retrieval
scoring remain unresolved.

## Context

ADR-0030 fixes an accepted completed sheet as one immutable in-memory value retaining
the exact submitted canonical scoring-sheet bytes, the authoritative stored trace set
by identity, and one canonical task-keyed record of six strict integer scores per
trace. It deliberately grants no persistence authority. ADR-0021 through ADR-0025
already fix the separately configured and diagnosed benchmark SQLite database, its
canonical-document storage pattern, packaged contiguous migration discipline,
immutable create/get semantics, and sanitized invalid-stored-evidence channel.

The completed sheet is human judgment over one immutable trace set, not another trace
set and not an automated retrieval score. Persisting only decomposed rubric columns
would create a second representation that could disagree with the accepted submitted
bytes. Storing the sheet in the trace-set row would mutate authoritative execution
evidence and couple two independently produced records. A separate database would
duplicate configuration, initialization, packaging, and diagnostics for evidence
whose owner already exists in the benchmark trace database.

## Decision

### Identity, ownership, and authoritative representation

One accepted completed human scoring sheet is identified and owned by the same sole
`run_id` that identifies its immutable stored trace set. At most one completed sheet
exists per run ID. Its exact `canonical_user_prompt_only_human_scoring_sheet_json`
version 1 `document_bytes`, already verified by ADR-0030 to contain complete scores
and unchanged source evidence, are the single authoritative stored representation.
The database stores no decomposed score columns, digest, status, derived total, or
second document identity.

The completed sheet occupies its own immutable row and never changes the
`user_prompt_only_trace_sets` row. Its `run_id` is both primary key and foreign key to
the trace-set row, with restricted update and delete. The relationship means a sheet
cannot be created without its owning stored trace set; foreign-key enforcement is
enabled on every adapter connection that can write the sheet.

### Storage seam and closed semantics

A persistence-neutral document port exposes only
`create(run_id, document_bytes) -> bytes | None` and
`get(run_id) -> bytes | None`. `None` means exactly a fresh successful insert for
`create` and absence for `get`; an occupied create returns the exact stored bytes.
The port declares one bare, argument-free invalid-stored-evidence marker for a row
whose document value is not bytes or whose stored document cannot be safely returned.
All other adapter exceptions remain ordinary operational failures.

An application storage coordinator consumes only an already accepted
`UserPromptOnlyCompletedHumanScoringSheet` for create and an explicit validated
`run_id` for get. It owns the closed
`canonical_user_prompt_only_completed_human_scoring_sheet_storage` version 1 result
contract:

- fresh create returns `stored` with the exact supplied completed-sheet object
- byte-equal repeated create is idempotent and returns `stored` with that exact
  supplied object
- byte-different canonical content under an occupied run ID returns `already_exists`
  and never replaces either document
- get returns `found` with a newly reconstructed accepted completed sheet, or
  `not_found` for an absent row
- ordinary adapter or authoritative-trace access exceptions become
  `storage_unavailable`
- malformed, noncanonical, incomplete, source-mismatched, run-ID-mismatched, or
  otherwise un-ingestible stored documents become `invalid_stored_evidence`
- a supplied completed sheet that no longer verifies against the current
  authoritative stored trace set becomes `invalid_source_evidence` before any write

Before create, the coordinator re-ingests the supplied exact bytes through the
existing ADR-0030 ingestor and requires the resulting accepted value to equal the
supplied source trace and scores. This proves that the referenced immutable trace row
still owns the sheet before the adapter writes. On an occupied create, the returned
stored bytes are also re-ingested before byte equality or conflict is reported, so
corruption takes precedence over `already_exists`. Every get re-ingests the stored
bytes against exactly one authoritative trace-set lookup and returns the reconstructed
accepted value. A missing or invalid owning trace for an existing sheet is invalid
stored evidence; trace storage unavailability remains storage unavailable. No stored
document is repaired, normalized, rewritten, or replaced.

All storage failures contain only the stable contract identity, closed outcome,
closed reason, and validated run ID. They contain no scoring-sheet bytes, task IDs,
scores, prompts, expected evidence, model output, database path, SQLite detail,
trace-decoder detail, or exception text.

### Schema, migration, packaging, and diagnostics

The existing `smc.adapters.persistence.benchmark_migrations` lineage advances from
version 1 to version 2 with packaged migration
`002_user_prompt_only_completed_human_scoring_sheets.sql`. It records version 2 and
creates exactly:

```sql
INSERT INTO schema_version(version) VALUES (2);

CREATE TABLE user_prompt_only_completed_human_scoring_sheets (
    run_id TEXT NOT NULL PRIMARY KEY CHECK (length(run_id) > 0),
    document BLOB NOT NULL CHECK (length(document) > 0),
    FOREIGN KEY (run_id) REFERENCES user_prompt_only_trace_sets(run_id)
        ON UPDATE RESTRICT ON DELETE RESTRICT
) STRICT, WITHOUT ROWID;
```

`BLOB`, `STRICT`, and `WITHOUT ROWID` preserve exact bytes, reject coercion, and add
no surrogate identity. The migration is forward-only and never touches existing
trace-set documents. ADR-0024's packaging discipline adds the migration as an
explicit wheel force-include. ADR-0025's existing diagnostics discipline advances
the supported benchmark schema version to 2 and adds the completed-sheet table to
the expected benchmark tables; the existing check names, configured database path,
fresh-initialization probe, exact-version rule, integrity check, and corrective
actions remain unchanged. No configuration field, database file, initializer,
diagnostic check name, or CLI surface is added.

### Boundaries

The persisted record contains no authentication evidence, scorer identity, signature,
timestamp, note, lifecycle or correction state, retention policy, derived total,
aggregation, correction time, or report. Create is immutable; version 1 grants no
update, upsert, delete, correction, supersession, or replacement operation.

Human rubric scores remain separate from `BenchmarkRetrievalObservation`,
`BenchmarkRetrievalScore`, `BenchmarkRetrievalScoreSet`, every retrieval aggregation
and comparison, and their scorer. The table, port, coordinator, and adapter do not
import, store, calculate, aggregate, compare, or combine automated retrieval evidence.
Any report or cross-lineage interpretation requires a later decision.

The immutable model-weights identity remains exactly
`unsloth/Qwen3.8-27B-NVFP4` at Hugging Face Git revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. The repository name alone, a branch,
tag, tokenizer digest, configured served-model ID, or another checkpoint is never a
substitute.

## Consequences

Positive:

- exact submitted bytes remain the sole authority for the accepted human judgment
- the foreign key and mandatory re-ingestion keep every sheet bound to its immutable
  stored trace evidence
- exact-byte idempotency and immutable conflict refusal prevent silent correction or
  replacement
- the existing benchmark database configuration, initialization, packaging, and
  diagnostics seams extend without a new operational surface

Negative:

- reading one sheet also reads and decodes its complete owning trace set
- correction requires a future lifecycle decision because version 1 cannot replace a
  mistaken accepted sheet
- the database can hold only one completed human judgment per run until scorer and
  multi-reviewer identity are explicitly decided
- no CLI or filesystem ingestion path exists yet; callers use the application seam
