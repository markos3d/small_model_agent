# ADR-0034 — Exact Human-Score Aggregation

## Status

Accepted for Phase 5 version 1 exact aggregation of one explicitly identified
persisted completed `user_prompt_only` human scoring sheet. Authentication, scorer
identity, timestamps, lifecycle, retention, correction and replacement behavior,
correction time, thresholds, pass/fail judgments, run comparisons, report inclusion,
and every combination with automated retrieval evidence remain unresolved.

## Context

ADR-0029 fixes six ordered human rubric dimensions with strict integer scores from 0
through 4. ADR-0030 accepts a completed sheet only after exact document, task-binding,
stored-trace, and completion verification. ADR-0031 persists at most one immutable
accepted completed sheet per run ID and reconstructs it against its authoritative trace
set on every lookup. ADR-0032 exposes submission, and ADR-0033 deliberately reports only
the exact per-task human scores without aggregates.

Version 1 can therefore aggregate one complete, non-empty, authoritative matrix of
`task_count × 6` human integers. What remains undecided is the aggregation identity,
whether task and rubric totals have the same meaning, how task count affects each
denominator, whether division or floating point is admitted, and where the new evidence
is composed and exposed without changing ADR-0033's report contract.

Alternatives considered and rejected:

- **Arithmetic means or percentages** are rejected. Binary floating-point and rounded
  decimal representations lose exactness, while a displayed quotient can always be
  derived from an exact earned/possible pair outside this contract.
- **Reducing fractions to lowest terms** is rejected. Reduction erases the denominator's
  direct evidence of task count and rubric count; `6/8` and `3/4` have the same quotient
  but do not prove the same observed scope.
- **Averaging per-task totals** is rejected as an unnecessary intermediate operation.
  Summing the authoritative integers directly produces the same mathematical ratio and
  avoids inventing a per-task aggregate identity.
- **Averaging the six per-rubric ratios** is rejected as an interpretation step. The six
  denominators are equal for one complete sheet, so the exact cross-rubric sum expresses
  equal rubric weight directly without division.
- **Per-category, distribution, minimum, maximum, rank, or threshold evidence** is
  rejected. Each adds interpretation not required to produce exact suite-level score
  evidence from one sheet.
- **Adding aggregates to `canonical_user_prompt_only_human_scoring_report` version 1** is
  rejected. ADR-0033 closes that report at per-task scores with no aggregate fields; a
  report containing aggregates requires a later report-contract decision.
- **Persisting an aggregate document or derived columns** is rejected. Aggregation is a
  deterministic read-only projection of already authoritative persisted evidence and
  requires no second stored authority, schema, migration, configuration, or diagnostic.
- **Combining human and automated retrieval aggregation** is rejected. Their source
  evidence, scales, denominators, and meanings remain independent, and this run ID does
  not identify an automated retrieval score set.

## Decision

### Identity and authoritative source evidence

The version 1 aggregation identity is
`canonical_user_prompt_only_human_score_aggregation` version 1. One aggregation is
identified by the same explicit validated `run_id` that owns one persisted completed
human scoring sheet. It introduces no aggregate ID, task-aggregate ID, timestamp, scorer,
or content-derived identity.

The sole authoritative source is one
`UserPromptOnlyCompletedHumanScoringSheetFound` result returned by the ADR-0031 storage
coordinator for that run ID. The aggregation retains the exact reconstructed
`UserPromptOnlyCompletedHumanScoringSheet` object by identity. That object retains its
exact submitted bytes, canonical task-score records, and verified immutable source trace
set; no database row, submitted file, ADR-0033 report projection, or parallel score copy
is trusted directly.

The aggregation root contains exactly:

1. `format_identity`
2. `run_id`
3. the source `suite_id`
4. the fixed `user_prompt_only` `baseline_identity`
5. the exact model checkpoint as `repository_id` and immutable 40-hex Hugging Face Git
   `revision`
6. strict positive `task_count`
7. `rubric_aggregations`
8. `cross_rubric_aggregation`
9. the retained in-memory `source_completed_sheet`, which is authoritative source
   evidence but is omitted from CLI representations

The checkpoint is exactly `unsloth/Qwen3.8-27B-NVFP4` at revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. A model name alone, branch, tag, tokenizer
digest, configured served-model ID, or another checkpoint is never a substitute.

### Exact per-rubric semantics

`rubric_aggregations` contains exactly one entry for each rubric in ADR-0029 order:

1. `task_understanding`
2. `selected_files`
3. `selected_patterns`
4. `rule_compliance`
5. `plan_feasibility`
6. `risk_awareness`

Each entry contains exactly `rubric`, `earned_score`, and `possible_score`. For rubric
`r`, `earned_score` is the integer sum of the exact persisted `r` score across every
canonical task-score record. `possible_score` is exactly `4 × task_count`. Every task
therefore contributes one score and four possible points to every rubric, including a
task whose underlying model invocation failed but whose completed sheet contains the
required human judgment. No task is omitted, weighted, sorted, normalized, or grouped.

The ordered integer pair `(earned_score, possible_score)` is the exact normalized score
ratio evidence. It is never divided, rounded, expressed as floating point or percentage,
or reduced to lowest terms. Because a canonical suite and completed sheet are non-empty,
every per-rubric denominator is strictly positive.

### Exact cross-rubric semantics and task-count effects

`cross_rubric_aggregation` contains exactly `earned_score` and `possible_score`.
`earned_score` is the sum of all six per-rubric earned scores, equivalently the direct
sum of all `task_count × 6` persisted integers. `possible_score` is exactly
`4 × 6 × task_count`, equivalently the sum of the six per-rubric possible scores.

This gives every task equal weight within each rubric and every rubric equal weight in
the cross-rubric evidence. Adding one task adds exactly four possible points to every
per-rubric denominator and exactly 24 possible points to the cross-rubric denominator;
it does not change the weight of any rubric. The cross-rubric pair is not a grade,
average, threshold, pass/fail judgment, or comparison.

The contract validates all sums and denominators from the retained completed sheet,
including exact `task_count`, fixed rubric order, per-rubric values, and cross-rubric
values. A caller cannot construct valid aggregation evidence with missing, duplicated,
reordered, independently reconstructed, or inconsistent source values.

### Lookup, failure closure, and composition ownership

One application coordinator accepts an explicit `run_id`, validates it with the shared
ADR-0019 run-ID rule before storage access, and calls the existing completed-sheet
storage coordinator `get` exactly once. `not_found`, `storage_unavailable`, and
`invalid_stored_evidence` results pass through unchanged. Its only new closed production
failure is `invalid_run_id` under the aggregation identity. A found sheet is neither
decoded, ingested, nor loaded again: ADR-0031 already reconstructed it against exactly
one authoritative trace lookup.

The coordinator alone sums the completed-sheet task-score records and constructs the
closed aggregation. Domain validators own invariant enforcement. An invariant breach
over a found canonical completed sheet is an unexpected exception, following existing
composition discipline; it is sanitized only at the CLI boundary and never translated
into fabricated aggregation evidence.

The composition root owns production construction. It strictly resolves the repository
root, loads the existing configuration, requires the configured
`storage.benchmark_traces_path` to be an existing regular file before constructing
storage, and otherwise raises a dedicated sanitized human-score-aggregation precondition
with code `missing_benchmark_trace_database` and the existing corrective action to run
`smc init`. It constructs the existing trace and completed-sheet SQLite stores over that
one database and the aggregation coordinator. It performs no initialization, migration,
diagnostics, write, model execution, or network access.

### Separate CLI evidence and sanitized output

Aggregation is exposed through a new command, not through ADR-0033's report:

```bash
smc benchmark aggregate-human-scores [PATH] --run-id RUN_ID [--format human|json]
```

`PATH` defaults to `.`, `--run-id` is required and passed verbatim, and `--format` uses
the existing `human|json` output convention with `human` as the default. Success exits 0.
The JSON envelope contains command `benchmark aggregate-human-scores`, status
`aggregated`, and one `aggregation` object containing the exact root evidence except the
retained source object. The output writer keeps its existing compact, recursively
sorted-key JSON and one terminal LF behavior. Human output deterministically presents
the identity, run, suite, baseline, exact checkpoint, task count, the six rubric lines in
canonical order as `earned_score/possible_score`, and one cross-rubric line, with one
terminal LF. Neither representation is a `canonical_user_prompt_only_human_scoring_report`
document or changes that contract.

`ExitCode` gains exactly `BENCHMARK_HUMAN_SCORE_AGGREGATION_FAILURE = 9`. Invalid run ID,
absent completed sheet, invalid stored human evidence, and unavailable storage exit 9.
Failure output contains only command, `failed` status, stable contract identity, closed
outcome, closed reason, and explicit run ID. The missing-database precondition also exits
9 and contains only its code and corrective action. `ConfigurationError` retains exit 2;
unexpected exceptions retain exit 1 and the existing `--debug` re-raise behavior.

No failure output contains task IDs, task count, rubric names, scores, aggregates,
prompts, expected evidence, model output, submitted or stored bytes, database path,
SQLite detail, checkpoint configuration, source path, or exception text. No partial
aggregation is emitted.

### Boundaries

Version 1 adds no authentication, scorer identity, signature, timestamp, note,
lifecycle, retention, correction, replacement, supersession, correction time,
threshold, pass/fail judgment, run comparison, report inclusion, stored aggregation,
schema, migration, configuration field, diagnostic check, or model execution.

The aggregation domain, coordinator, composition, and CLI do not import, load,
construct, calculate, compare, or combine any `BenchmarkRetrievalObservation`,
`BenchmarkRetrievalScore`, `BenchmarkRetrievalScoreSet`, retrieval aggregation,
retrieval comparison, or automated scorer result.

## Constraints

- ADR-0019 through ADR-0033 remain unchanged; this decision consumes their accepted
  identity, ordering, lookup, persistence, configuration, diagnostics, and CLI
  conventions without reopening them.
- `canonical_user_prompt_only_human_scoring_report` version 1 remains byte- and
  semantics-unchanged. Aggregate inclusion in any report requires a later report
  contract decision.
- The exact unreduced integer pairs are evidence, not a threshold or judgment.
- Tests use storage doubles or temporary SQLite databases and temporary workspace
  configuration only, with no model execution or real network access.
- This decision adds no code. The domain model, aggregation coordinator, composition
  builder and precondition, CLI command and exit code, and unit, integration, and
  acceptance tests are the next slice.

## Consequences

Positive:

- every aggregate is exactly reproducible from one verified persisted completed sheet
- unreduced possible-score denominators retain the observed task and rubric scope
- per-rubric and cross-rubric evidence have explicit, validation-enforced meanings
- a separate command exposes aggregation without silently changing ADR-0033's report

Negative:

- consumers that need a decimal display must choose their own rounding outside this
  contract
- suites with different task counts have different denominators and are not compared by
  this contract
- category breakdowns, distributions, thresholds, and reports containing aggregates
  require later decisions
