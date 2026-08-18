# ADR-0036 — Human-Score Comparison Report

## Status

Accepted for Phase 5 version 1 reporting of the exact comparison between two ordered,
distinct, comparable persisted completed `user_prompt_only` human scoring sheets.
Authentication, scorer identity, timestamps, lifecycle, retention, correction and
replacement behavior, correction time, thresholds, pass/fail judgments, ranking,
statistical significance, and every combination with automated retrieval evidence
remain unresolved.

## Context

ADR-0033 closes `canonical_user_prompt_only_human_scoring_report` version 1 as the
per-task human-only report for one completed sheet and excludes aggregates and
comparisons. ADR-0034 separately closes exact aggregation, and ADR-0035 closes the exact
ordered reference-versus-candidate comparison while deferring report inclusion. All
three contracts and their implemented CLI outputs remain byte- and semantics-unchanged.

ADR-0035 already owns every substantive judgment: ordered distinct run roles, two
authoritative aggregations, complete canonical source-suite equality, task-count
effects, six ordered source ratios, one cross-rubric source ratio, exact signed
candidate-minus-reference differences, lookup order, and sanitized failure closure.
Only the report identity and presentation boundary remain to decide.

Alternatives considered and rejected:

- Adding comparison fields to `canonical_user_prompt_only_human_scoring_report` version
  1 is rejected. That report is identified by one run and explicitly excludes
  comparison.
- Calling this version 2 of ADR-0033's report is rejected. An ordered run pair and its
  accepted comparison are a different report subject, not a revised one-run report.
- Treating ADR-0035's `compare-human-scores` output as a report contract is rejected.
  ADR-0035 explicitly excludes report inclusion, and a CLI envelope is not a versioned
  domain report identity.
- Copying or recalculating comparison fields from sheets, aggregations, or CLI payloads
  is rejected. It would create a second arithmetic and comparability authority.
- Persisting reports or adding schema, configuration, or diagnostics is rejected. This
  report is a deterministic read-only presentation over persisted source evidence.

## Decision

### New report identity and authoritative source

This is a new report contract, not a new version of an existing report. Its identity is
`canonical_user_prompt_only_human_score_comparison_report` version 1. One report is
identified by the ordered `reference_run_id` and `candidate_run_id` already retained by
its source comparison. It introduces no report ID, comparison ID, unordered-pair
identity, timestamp, scorer, or content-derived identity.

The sole authoritative source is one exact `UserPromptOnlyHumanScoreComparison` returned
by the ADR-0035 comparison coordinator. The report retains that comparison object
unchanged by identity. Its immutable root contains exactly:

1. the report `format_identity`
2. the retained source `comparison`

The report neither copies nor recalculates any identity, task count, ratio, difference,
checkpoint value, rubric record, aggregation, completed sheet, or trace value. Domain
validation requires the retained comparison to satisfy the complete ADR-0035 contract.

The exact model-weights identity remains `unsloth/Qwen3.8-27B-NVFP4` at immutable
Hugging Face Git revision `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. It is obtained
only through the validated source comparison. A floating branch, tag, model name alone,
tokenizer digest, configured served-model ID, or another checkpoint is never a
substitute.

### Ordered roles, comparability, and task-count effects

The report presents the source comparison's caller-supplied order unchanged:
`reference_run_id` remains the subtraction reference and `candidate_run_id` remains the
candidate. It never sorts or swaps them. Distinctness and complete canonical source-suite
equality remain ADR-0035 judgments; the report requires a valid source comparison and
never weakens comparability to suite ID, task count, rubric names, or normalized ratios.

The shared positive `task_count` is presented unchanged. Each per-rubric source ratio
and signed difference retains the shared unreduced denominator `4 × task_count`; the
cross-rubric records retain `24 × task_count`. Adding a task changes those denominators
and the complete suite, so runs over the enlarged and earlier suites cannot produce a
comparison report. No task is omitted, paired independently, weighted, or normalized
across unequal populations.

### Exact evidence and deterministic ordering

The report presents every public source-comparison field exactly once beneath
`comparison`: its identity, ordered run IDs, shared suite, `user_prompt_only` baseline,
exact checkpoint, task count, six rubric comparisons, and cross-rubric comparison. The
two source aggregations retained in memory by ADR-0035 remain omitted from CLI output.

Rubrics remain in ADR-0029 order. Each presents the unchanged reference and candidate
earned-score/possible-score records and exact signed candidate-minus-reference numerator
over their shared unreduced denominator. The cross-rubric comparison follows the six
rubric records. No division, floating point, rounding, percentage, fraction reduction,
threshold, winner, improvement or regression label, rank, pass/fail judgment, or
statistical claim is added.

### Failure closure and composition ownership

One application report producer accepts explicit `reference_run_id` and
`candidate_run_id` values and calls the existing ADR-0035 comparator exactly once. Every
closed comparison failure passes through unchanged by identity, including invalid or
identical run IDs, lookup failures, and `incomparable_source_suite`. The producer
performs no separate lookup, aggregation, suite comparison, or arithmetic. It constructs
a report only after success; no partial report is returned. Invalid source evidence is
an unexpected invariant breach, never fabricated report evidence.

The composition root strictly resolves the repository root, loads existing
configuration, and requires `storage.benchmark_traces_path` to be an existing regular
file before constructing storage. Otherwise it raises a dedicated sanitized
comparison-report precondition with code `missing_benchmark_trace_database` and the
existing corrective action to run `smc init`. It constructs the existing SQLite stores,
storage coordinators, ADR-0034 aggregator, ADR-0035 comparator, and report producer. It
performs no initialization, migration, diagnostics, write, model execution, or network
access.

### Separate CLI and sanitized output

The report is exposed without changing any existing command:

```bash
smc benchmark report-human-score-comparison [PATH] \
  --reference-run-id REFERENCE_RUN_ID \
  --candidate-run-id CANDIDATE_RUN_ID \
  [--format human|json]
```

`PATH` defaults to `.`, both run IDs are required and passed verbatim, and `--format`
uses the existing convention with `human` as default. Success exits 0. JSON contains
command `benchmark report-human-score-comparison`, status `reported`, and one `report`
object containing the report identity plus one `comparison` object with ADR-0035's exact
public evidence. The output writer retains compact recursively sorted-key JSON and one
terminal LF.

Human output presents a comparison-report heading and identity, ordered run IDs, shared
suite, baseline, exact checkpoint, task count, six canonical rubric lines, and one
cross-rubric line. Each line gives the reference ratio, candidate ratio, and signed
difference as `numerator/denominator`. One terminal LF is emitted.

`ExitCode` gains exactly
`BENCHMARK_HUMAN_SCORE_COMPARISON_REPORT_FAILURE = 11`. Closed comparison failures exit
11 with only command, `failed` status, the unchanged comparison contract identity,
outcome, reason, and two explicit ordered run IDs. The missing-database precondition also
exits 11 with only its code and corrective action. `ConfigurationError` retains exit 2;
unexpected exceptions retain exit 1 and the existing `--debug` re-raise behavior.

No failure contains a score, task ID, task count, rubric name, aggregate, difference,
suite content or ID, prompt, expected evidence, model output, submitted or stored bytes,
database path, SQLite detail, checkpoint configuration, source path, or exception text.
No partial report is emitted.

### Boundaries

Version 1 adds no authentication, scorer identity, signature, timestamp, note,
lifecycle, retention, correction, replacement, supersession, correction time,
threshold, pass/fail judgment, ranking, statistical significance, stored report, schema,
migration, configuration field, diagnostic check, or model execution.

The report domain, producer, composition, and CLI do not import, load, construct,
calculate, compare, or combine automated retrieval observations, scores, aggregations,
comparisons, or scorer results.

## Constraints

- ADR-0019 through ADR-0035 remain unchanged.
- `canonical_user_prompt_only_human_scoring_report` version 1,
  `canonical_user_prompt_only_human_score_aggregation` version 1, and
  `canonical_user_prompt_only_human_score_comparison` version 1 remain byte- and
  semantics-unchanged.
- Tests use storage doubles or temporary SQLite databases and temporary workspace
  configuration only, with no model execution or real network access.
- This decision adds no code. The report model, producer, composition builder and
  precondition, CLI command and exit code, and unit, integration, and acceptance tests
  are the next slice.

## Consequences

Positive:

- comparison gains a versioned report identity without changing existing contracts
- identity-retained source evidence leaves all judgments under ADR-0035 authority
- report production performs one comparison and no parallel lookup or calculation
- deterministic success and sanitized failure output follow existing CLI discipline

Negative:

- visible evidence overlaps `compare-human-scores`; the new value is report identity,
  not another calculation
- per-task scores remain in separate unchanged ADR-0033 reports
- signed-difference interpretation remains outside the contract
