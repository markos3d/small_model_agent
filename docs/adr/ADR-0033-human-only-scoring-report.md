# ADR-0033 — Human-Only Scoring Report

## Status

Accepted for Phase 5 version 1 reporting of one explicitly identified persisted
completed `user_prompt_only` human scoring sheet. Human-score aggregation,
authentication, scorer identity, timestamps, lifecycle, retention, correction and
replacement behavior, correction time, and every combination with automated retrieval
evidence remain unresolved.

## Context

ADR-0029 fixes the six ordered human rubric dimensions and their strict integer
0-through-4 scale. ADR-0030 accepts a completed sheet only after exact document,
task-binding, stored-trace, and score-completion verification. ADR-0031 persists at most
one immutable accepted completed sheet per run ID as its exact canonical submitted bytes
and reconstructs it through authoritative stored-trace verification on every lookup.
ADR-0032 exposes submission without adding report or aggregation authority.

The roadmap names `smc benchmark report`, but no accepted contract identifies which
stored evidence it reads, what it presents, whether it aggregates scores, or how lookup
and storage failures cross the CLI. The automated retrieval lineage already has exact
ratio aggregation contracts, but those observations, scores, aggregations, and
comparisons have a different authority and meaning from the six human judgments.

Alternatives considered and rejected:

- **Computing rubric totals, an overall total, an average, or a normalized ratio** is
  rejected for version 1. Each choice fixes new aggregation meaning, including how task
  count and rubric count affect interpretation. The per-task completed judgments are
  already meaningful report evidence and do not require that separate decision.
- **Combining human scores with automated retrieval results** is rejected. No accepted
  binding identifies a retrieval score set for this run, and the lineages have different
  scales and authorities.
- **Reporting directly from submitted filesystem bytes** is rejected. ADR-0031 makes the
  persisted completed sheet, re-ingested against its immutable stored trace owner, the
  authoritative accepted judgment.
- **Loading the completed-sheet row directly in the CLI** is rejected. It would bypass
  the storage coordinator's canonical decoding, source verification, run-ID check, and
  sanitized failure contract.
- **Including prompts, expected evidence, model output, or submitted document bytes** is
  rejected. Those values are unnecessary to present the accepted scores and are
  sensitive review evidence.
- **Adding a report table or stored report document** is rejected. Version 1 is a
  deterministic read-only projection of existing authoritative evidence, not new
  evidence requiring persistence.

## Decision

### Identity and authoritative source

The version 1 report identity is `canonical_user_prompt_only_human_scoring_report`
version 1. One report is identified by the same explicit validated `run_id` that owns
one persisted completed human scoring sheet. The report introduces no report ID,
content-derived identity, task-report identity, timestamp, or lifecycle identity.

The sole authoritative source is one
`UserPromptOnlyCompletedHumanScoringSheetFound` result returned by the accepted
ADR-0031 storage coordinator for that run ID. The report retains the exact reconstructed
`UserPromptOnlyCompletedHumanScoringSheet` object by identity and projects only evidence
already present in it and its verified immutable source trace set. The report never
trusts an unverified database row, submitted file, CLI payload, or reconstructed parallel
score record.

One application coordinator accepts the explicit run ID, validates it with the shared
ADR-0019 run-ID rule before storage access, and calls the existing completed-sheet
storage coordinator `get` exactly once. `not_found`, `storage_unavailable`, and
`invalid_stored_evidence` pass through unchanged. Its only new closed production failure
is `invalid_run_id`, under the report identity. A found sheet is not decoded, ingested,
or looked up a second time by the report coordinator; ADR-0031 already performed the
authoritative stored-trace verification while constructing the found result.

### Report evidence and ordering

The immutable report root contains exactly:

1. the report `format_identity`
2. the validated `run_id`
3. the source suite's stable `suite_id`
4. the fixed `user_prompt_only` baseline identity
5. the exact model-weights identity as `repository_id` and immutable 40-hex Hugging Face
   Git `revision`
6. `task_scores`, containing one entry per completed-sheet task score

Each task entry contains exactly its `task_id`, the source benchmark task `category`, and
the six human rubric fields in this fixed order:

1. `task_understanding`
2. `selected_files`
3. `selected_patterns`
4. `rule_compliance`
5. `plan_feasibility`
6. `risk_awareness`

Every value is the exact strict integer from 0 through 4 in the persisted completed
sheet. Task entries follow the completed sheet's canonical source-trace order. The
coordinator neither sorts by score nor changes the accepted task ordering, and it
preserves the task-score records by identity inside the report entries.

Version 1 contains no exact aggregate evidence. It has no per-task total, per-rubric
total, overall total, numerator, denominator, ratio, average, percentage, distribution,
minimum, maximum, rank, threshold, pass/fail judgment, or comparison. The complete
ordered per-task rubric evidence is the meaningful report. Any derived human-score
aggregation requires a separate future decision and is not a prerequisite for this
version.

The checkpoint is exactly `unsloth/Qwen3.8-27B-NVFP4` at Hugging Face Git revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. The repository name alone, a branch, tag,
tokenizer digest, configured served-model ID, or another checkpoint is never a
substitute.

### Composition and database precondition

The composition root owns production construction. It strictly resolves the repository
root, loads the existing `.smc/config.yaml`, and uses only the existing resolved
`storage.benchmark_traces_path`. Before constructing storage adapters it requires that
path to be an existing regular file. Otherwise it raises a sanitized
`BenchmarkHumanScoringReportPreconditionError` with code
`missing_benchmark_trace_database` and corrective action to run `smc init`.

The builder constructs the existing SQLite trace-set store and completed-sheet store over
the same configured database, the existing trace and completed-sheet storage
coordinators, and the report coordinator. It constructs no runner, loader, decoder,
ingestor outside the existing storage coordinator, automated retrieval scorer, or
network client. It never initializes, migrates, diagnoses, repairs, writes, or deletes
the database. The existing schema version 2, migration lineage, configuration, and
diagnostic checks are sufficient and remain unchanged.

### CLI representation, output, and exit codes

The command is:

```bash
smc benchmark report [PATH] --run-id RUN_ID [--format human|json]
```

`PATH` is the repository root and defaults to `.`. `--run-id` is required and passed
verbatim to the report coordinator. `--format` uses the existing `OutputFormat` and
defaults to `human`.

Success exits `SUCCESS` (0). Both representations contain only the report identity,
`run_id`, `suite_id`, baseline identity, exact checkpoint, canonical task entries, and
their six scores:

- JSON uses the existing output-writer convention: one compact JSON object, UTF-8,
  lexicographically sorted object keys at every level, and one terminal LF. The CLI
  envelope contains `command: "benchmark report"`, `status: "reported"`, and one
  `report` object with the exact report evidence.
- Human output is deterministic plain text with a report heading, identity, run, suite,
  baseline, checkpoint, and `Task scores:` lines in that order. Each task line contains
  task ID, category, and the six `name=value` pairs in rubric order. One terminal LF is
  emitted. It contains no summary or aggregate line.

`ExitCode` gains exactly `BENCHMARK_HUMAN_SCORING_REPORT_FAILURE = 8`. An invalid run ID,
an absent completed sheet, invalid stored human scoring evidence, or unavailable storage
exits 8. Through the existing output writer, failure output contains only command,
`failed` status, stable contract identity, closed outcome, closed reason, and the explicit
run ID. The missing-database precondition also exits 8 and contains only its closed code
and corrective action. `ConfigurationError` retains exit 2. Unexpected exceptions retain
exit 1 and the existing `--debug` re-raise behavior; without debug they are reported only
as `unexpected_failure`, never with exception text.

Failure output contains no score, task ID, category, prompt, expected evidence, model
output, submitted or stored bytes, database path, SQLite detail, source path, checkpoint
configuration, or exception text. No partial report is emitted on failure.

### Boundaries

The report is human-only: its domain, coordinator, composition, and CLI do not import,
load, construct, calculate, aggregate, compare, or display any
`BenchmarkRetrievalObservation`, `BenchmarkRetrievalScore`,
`BenchmarkRetrievalScoreSet`, retrieval aggregation, retrieval comparison, or automated
scorer result.

Version 1 adds no authentication, scorer identity, signature, timestamp, note, lifecycle,
retention, correction, replacement, supersession, correction time, aggregation, stored
report, schema, migration, configuration field, diagnostic check, or model execution.

## Constraints

- ADR-0019 through ADR-0032 remain unchanged; this decision composes their accepted
  lookup and persistence interfaces without reopening their identity, canonical bytes,
  ordering, configuration, schema, migration, diagnostics, or CLI rules.
- The persisted completed sheet and its owning immutable trace set remain authoritative;
  the report is a read-only projection and never becomes another stored representation.
- The model-weights identity remains the exact repository and 40-hex revision stated
  above in every report.
- Tests use temporary SQLite databases only and perform no model execution or real
  network access.
- This decision adds no code. The report model, coordinator, composition builder, CLI
  command, exit-code member, and unit and acceptance tests are the next slice.

## Consequences

Positive:

- one explicit run ID yields a deterministic, sanitized view of the exact persisted human
  judgments through the already verified storage seam
- per-task rubric evidence remains inspectable without prematurely defining aggregate
  meaning
- the existing database, configuration, diagnostics, and immutable evidence contracts
  need no change
- human judgment remains fully separate from automated retrieval evidence

Negative:

- readers must interpret the per-task rubric values without a summary statistic
- comparing runs or judging a threshold requires later aggregation and comparison
  decisions
- version 1 reports only the one immutable completed judgment allowed by ADR-0031 and
  cannot identify who supplied it or when
