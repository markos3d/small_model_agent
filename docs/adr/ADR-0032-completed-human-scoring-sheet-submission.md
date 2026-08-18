# ADR-0032 — Completed Human Scoring Sheet Submission

## Status

Accepted for Phase 5 version 1 loading and CLI submission of one explicitly supplied
completed `user_prompt_only` human scoring sheet through the existing ingestion and
persistence seams. Authentication, scorer identity, timestamps, lifecycle, retention,
aggregation, correction time, report generation, and every combination with automated
retrieval evidence remain unresolved.

## Context

ADR-0029 fixes the exact editable
`canonical_user_prompt_only_human_scoring_sheet_json` version 1 bytes. ADR-0030 fixes
pure in-memory decoding and ingestion of those bytes against one immutable stored trace
set. ADR-0031 fixes immutable persistence in the configured benchmark trace database:
exact-byte repeated creates are idempotent, different valid content under an occupied
run ID is `already_exists`, and corrupt or unavailable evidence fails closed. None of
those decisions grants filesystem-loading, composition, or CLI authority.

The repository already has one explicit-path filesystem precedent. The benchmark-suite
loader accepts an absolute `Path`, follows an explicitly named symlink to a regular-file
target, performs one bounded binary read, and compares path and open-file identity before
and after that read. The benchmark CLI resolves relative input paths against its explicit
repository-root argument, checks the configured benchmark database before work, uses one
command-family exit code for closed failures, and never exposes exception text or
sensitive document content.

Alternatives considered and rejected:

- **Passing `Path` directly to ingestion or persistence** is rejected. It would mix
  filesystem races and host failures into modules whose accepted interfaces consume
  bytes and accepted in-memory values only.
- **Reading without a fixed bound** is rejected. A human-editable file is untrusted
  boundary input, and a stable versioned loader must bound memory before decoding.
- **Rejecting all symlinks** is rejected. The established explicit-path loader follows an
  explicitly selected symlink while proving the target remains one regular file; the
  same behavior is useful for review artifacts staged outside the workspace.
- **Storing immediately after decoding** is rejected. ADR-0030 ingestion is the sole
  authority for task binding, immutable-source equality, and score completion, and
  ADR-0031 accepts only its completed value.
- **Adding a second persistence operation specialized for CLI submission** is rejected.
  It would duplicate ADR-0031's re-verification, idempotency, conflict, corruption, and
  sanitized-failure judgments.
- **Initializing, migrating, or diagnosing the database in the submission command** is
  rejected. `smc init` owns forward migration, `smc doctor` owns exact-version and
  integrity diagnostics, and existing benchmark commands require the configured file to
  exist without mutating it first.
- **Reporting scores, task IDs, prompts, output, bytes, or resolved symlink targets** is
  rejected. They are sensitive review or host evidence and are unnecessary to act on a
  closed submission result.

## Decision

### Explicit path and stable bounded loading

The version 1 loader identity is
`canonical_user_prompt_only_completed_human_scoring_sheet_json_loader` version 1. Its
single operation accepts exactly one absolute `pathlib.Path`; any other type or a
relative path is programmer error and raises `ValueError` before filesystem access. The
accepted source identity is that exact absolute path object. The loader never derives a
repository-relative identity, searches a directory, or records the resolved target.

The fixed maximum is 64 MiB (`67,108,864` bytes). This is a loader safety bound, not a
second scoring-sheet schema constraint. Before opening the target, the adapter resolves
the explicit path strictly, follows an explicit symlink, and captures target mode,
device, inode, size, and nanosecond modification time. The target must be a regular file.
An observed size above the maximum is rejected before content is read. The adapter then
opens the resolved target in binary mode and reads at most maximum plus one byte while
capturing the same identity from the open file immediately before and after the read.
After close it re-resolves the explicit path and captures target identity again.

A read is stable only when the pre-open path identity, both open-file identities, and
post-close path identity are equal; the explicit path still resolves to the same target;
the read length equals the final size; and the length does not exceed the maximum. A
symlink retarget, replacement, truncation, extension, metadata change, disappearance, or
over-bound streaming read therefore fails closed. No retry or second read occurs.

The closed filesystem reasons are exactly `missing_file`, `non_regular_file`,
`inaccessible_file`, `changed_during_read`, and `file_too_large`. Failure evidence
contains only the loader identity, failed outcome, reason, exact explicit source path,
fixed maximum, and optional observed size. It never contains bytes read, a resolved
target, mode/device/inode/mtime evidence, host exception text, parsed content, run ID,
task ID, score, prompt, expected evidence, or model output.

A stable read passes the exact bytes once to the existing
`canonical_user_prompt_only_human_scoring_sheet_json_decoder` version 1. Loader success
retains the exact explicit source path, maximum, and complete decoder result unchanged by
identity; it does not duplicate document bytes. Decoder failure is still a successful
filesystem read and retains ADR-0030's sanitized decoder failure unchanged.

### Submission composition and database precondition

One application coordinator composes the existing seams. Its operation accepts exactly
one loader result. A filesystem failure passes through unchanged. A successful read whose
decoder result is a decoding failure returns that exact failure unchanged and performs no
trace lookup or completed-sheet write. A decoding success passes its exact document bytes
to the existing `UserPromptOnlyHumanScoringSheetIngestor`. Any ingestion or authoritative
trace lookup failure returns unchanged and performs no completed-sheet write. One accepted
`UserPromptOnlyCompletedHumanScoringSheet` is passed unchanged to the existing
`UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator.store`, and that existing
storage result is returned unchanged.

This sequence intentionally performs the ingestion lookup and then ADR-0031's mandatory
pre-write re-ingestion lookup. The first creates the only value the persistence interface
admits; the second proves at write time that its immutable owning trace still exists and
matches. The submission coordinator adds no failure vocabulary and catches no exception.

The composition root exposes one explicit-path loader builder and one submission builder.
The submission builder resolves the repository root, loads `.smc/config.yaml`, and uses
only the existing resolved `storage.benchmark_traces_path`. Before constructing either
SQLite store it requires that path to be an existing regular file. Otherwise it raises a
sanitized `BenchmarkScoringSheetSubmissionPreconditionError` with code
`missing_benchmark_trace_database` and corrective action to run `smc init`. It constructs
the existing trace store and completed-sheet store over that same database, their existing
coordinators, the ingestor, and the submission coordinator. It constructs no runner and
performs no network access. It does not initialize, migrate, repair, diagnose, or delete
the database; schema and integrity remain `smc doctor` responsibilities.

### CLI, output, and exit codes

The command is:

```bash
smc benchmark submit-scoring-sheet [PATH] --sheet SHEET_FILE [--format human|json]
```

`PATH` is the repository root and defaults to `.`. `--sheet` is required. An absolute
sheet path is passed unchanged; a relative sheet path is joined to the strictly resolved
repository root, producing the absolute explicit path passed to the loader. This
resolution does not resolve a symlink or expose its target. The command builds the
submission coordinator first, then loads the explicit sheet path, then submits the loader
result. Consequently a missing configured database fails before the sheet is read.

`ExitCode` gains exactly `BENCHMARK_SCORING_SHEET_SUBMISSION_FAILURE = 7`:

- `UserPromptOnlyCompletedHumanScoringSheetStored` exits `SUCCESS` (0). Through the
  existing `OutputWriter`, human and JSON output report only command
  `benchmark submit-scoring-sheet`, status `stored`, the validated run ID, the explicit
  absolute sheet path, and completed task count. ADR-0031 deliberately does not
  distinguish a fresh insert from an exact-byte idempotent repeat, so neither does the
  command.
- Every closed loader, decoder, ingestion, authoritative-trace lookup, or completed-sheet
  storage failure exits 7. Output reports only the command, `failed` status, stable
  contract identity, outcome, closed reason, the explicit absolute sheet path, and the
  validated root run ID when the returned evidence already carries one. The
  missing-database precondition also exits 7 and reports only its closed code and
  corrective action.
- `ConfigurationError` retains `INVALID_CONFIGURATION` (2). An unexpected exception
  retains `GENERAL_FAILURE` (1) and the existing `--debug` re-raise behavior; without
  debug it is reported only as `unexpected_failure`, never with exception text.

No output contains submitted or stored bytes, canonical replacements, parsed fragments,
scores, task IDs, prompts, expected evidence, model output, database path, resolved
symlink target, SQLite detail, or exception text. The explicit sheet path is retained
because it is caller-supplied command evidence; no other host path crosses.

### Idempotency, conflicts, and boundaries

Path identity has no persistence meaning. Submitting byte-identical valid sheets from the
same or different explicit paths is the ADR-0031 idempotent-create case and succeeds as
`stored`. Submitting different valid completed bytes for an occupied run ID returns
`already_exists`, exits 7, and never replaces the stored document. Loader, decoder,
ingestion, invalid-source, invalid-stored, unavailable-storage, and conflict outcomes are
reported exactly at their existing seams; the CLI never reclassifies them.

The loader reads and delegates decoding only. The ingestor owns canonical JSON meaning,
task binding, immutable source comparison, and completion. The persistence coordinator
owns authoritative re-verification, immutable create, exact-byte idempotency, conflict,
corruption, and storage closure. The CLI owns repository-relative path resolution,
composition invocation, output projection, and exit codes only.

Version 1 adds no authentication, scorer identity, signature, timestamp, note, lifecycle,
retention, correction, replacement, aggregation, correction time, or report. It does not
import, load, calculate, store, aggregate, compare, report, or combine any
`BenchmarkRetrievalObservation`, `BenchmarkRetrievalScore`,
`BenchmarkRetrievalScoreSet`, retrieval aggregation, or retrieval comparison.

## Constraints

- ADR-0019 through ADR-0031 remain unchanged; this decision composes their accepted
  interfaces without reopening their identities, ordering, canonical bytes, lookup,
  persistence, migration, configuration, or diagnostics rules.
- The model-weights identity remains exactly `unsloth/Qwen3.8-27B-NVFP4` at Hugging Face
  Git revision `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. A branch, tag, model name alone,
  tokenizer digest, configured served-model ID, or another checkpoint is never a
  substitute.
- Tests use temporary filesystem inputs and temporary SQLite databases only, with no model
  execution or real network access.
- This decision adds no schema, migration, configuration field, diagnostic check,
  authentication, scorer metadata, report, or code. The loader result contract, adapter,
  submission coordinator, composition, CLI command, exit-code member, and unit,
  integration, and acceptance tests are the next slice.

## Consequences

Positive:

- one explicit file reaches immutable persistence without widening the accepted decoding,
  ingestion, or storage interfaces
- stable single-read evidence closes symlink and replacement races while retaining no
  sensitive failure bytes
- exact-byte idempotency and conflict refusal remain one persistence judgment shared by
  application and CLI callers
- configuration, migration, diagnostics, and model execution remain untouched

Negative:

- a valid canonical sheet larger than 64 MiB cannot be submitted through version 1
- one successful submission performs two authoritative trace lookups because accepted
  ingestion and write-time persistence verification are deliberately separate
- a database precondition failure takes precedence over a sheet filesystem or decoding
  failure
- version 1 cannot correct or replace an accidentally stored human judgment
