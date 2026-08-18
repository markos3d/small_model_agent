# ADR-0035 — Exact Human-Score Comparison

## Status

Accepted for Phase 5 version 1 exact comparison of two explicitly identified persisted
completed `user_prompt_only` human scoring sheets. Authentication, scorer identity,
timestamps, lifecycle, retention, correction and replacement behavior, correction time,
thresholds, pass/fail judgments, ranking, statistical significance, report inclusion,
and every combination with automated retrieval evidence remain unresolved.

## Context

ADR-0034 fixes one exact human-score aggregation as six ordered per-rubric
earned-score/possible-score pairs and one cross-rubric pair, derived from one
authoritative persisted completed scoring sheet. It admits no comparison and explains
that task count remains visible in every unreduced denominator. ADR-0033 separately
closes the human-only scoring report at exact per-task scores without aggregates or
comparisons.

Version 1 can therefore compare two exact aggregation results without changing either
source contract. What remains undecided is which run is subtracted from which, whether
different suites or task counts are meaningful comparison subjects, how to represent an
exact difference without floating point, how failures from two ordered lookups compose,
and how the result crosses the CLI without becoming a judgment or a report.

Alternatives considered and rejected:

- **An unordered run pair** is rejected. A signed difference requires a stable
  subtraction direction, and sorting caller-supplied run IDs would silently change the
  intended roles.
- **Comparing sheets from different benchmark suites** is rejected. Rubric names and
  score bounds alone do not establish that the runs judged the same tasks, prompts,
  repository revisions, or expected evidence. Matching only `suite_id` or task count is
  also insufficient because independently reconstructed suites can reuse an identifier
  while carrying different task evidence.
- **Allowing unequal task counts through normalized division** is rejected. A ratio can
  hide that different populations were judged; version 1 comparison requires the same
  complete suite and therefore the same canonical task set and task count.
- **A raw earned-score difference without its possible-score scope** is rejected. The
  integer alone loses the task-count denominator and cannot express the exact normalized
  difference fixed by ADR-0034.
- **Floating-point, decimal, percentage, or reduced-fraction differences** are rejected.
  They either lose exactness or erase the direct denominator evidence of the shared task
  and rubric scope.
- **`better`, `worse`, winner, rank, threshold, or pass/fail outcomes** are rejected.
  A signed exact difference is sufficient evidence; interpretation is outside this
  contract.
- **Adding comparison fields to either ADR-0033's report or ADR-0034's aggregation** is
  rejected. Both version 1 contracts are closed, and report inclusion requires its own
  later report-contract decision.
- **Persisting a comparison document or derived columns** is rejected. The comparison is
  a deterministic read-only projection over two already authoritative persisted sheets
  and needs no second stored authority, schema, migration, configuration, or diagnostic.
- **Combining human and automated retrieval comparisons** is rejected. Their sources,
  scales, denominators, identities, and meanings remain independent.

## Decision

### Identity, ordered roles, and authoritative source evidence

The version 1 comparison identity is
`canonical_user_prompt_only_human_score_comparison` version 1. One comparison is
identified by an ordered pair of distinct validated run IDs:

1. `reference_run_id` identifies the persisted completed sheet whose aggregation is the
   subtraction reference.
2. `candidate_run_id` identifies the persisted completed sheet whose aggregation is
   compared with that reference.

The order is caller supplied and never sorted. Swapping the roles creates a different
comparison and negates every difference numerator. Equal run IDs fail closed as
`identical_run_ids`; version 1 never compares one persisted judgment with itself. No
comparison ID, unordered-pair identity, task-comparison ID, timestamp, scorer, or
content-derived identity is introduced.

The sole authoritative sources are two exact
`UserPromptOnlyHumanScoreAggregation` values returned by two ordered calls to the
existing ADR-0034 aggregator: reference first, candidate second. The comparison retains
both aggregation objects unchanged by identity. Each aggregation already retains its
exact reconstructed completed sheet, canonical task-score records, submitted bytes, and
verified immutable trace set. No database row, submitted file, ADR-0033 report,
independently recalculated sum, or parallel score copy is trusted directly.

The comparison root contains exactly:

1. `format_identity`
2. `reference_run_id`
3. `candidate_run_id`
4. the shared source `suite_id`
5. the fixed `user_prompt_only` `baseline_identity`
6. the exact model checkpoint as `repository_id` and immutable 40-hex Hugging Face Git
   `revision`
7. the shared strict positive `task_count`
8. `rubric_comparisons`
9. `cross_rubric_comparison`
10. retained in-memory `reference_aggregation` and `candidate_aggregation` source
    evidence, both omitted from CLI representations

The checkpoint is exactly `unsloth/Qwen3.8-27B-NVFP4` at revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. A model name alone, branch, tag,
tokenizer digest, configured served-model ID, or another checkpoint is never a
substitute.

### Comparability and task-count effects

The two aggregations are comparable only when their complete canonical source
`BenchmarkSuite` values are equal, not merely when their `suite_id` or task counts are
equal. Equality therefore proves the same suite identity, canonical task IDs and order,
task categories, prompts, repository revisions, and expected evidence. It also entails
equal positive task counts and equal ADR-0034 possible scores. A different suite value
fails closed as `incomparable_source_suite`; no partial comparison is returned.

The source run IDs must remain distinct, but repository execution evidence and model
outputs may differ: those differences are why two human judgments over the same suite
are compared. The baseline and exact checkpoint are already fixed by ADR-0034 and are
validated again at the comparison root.

Adding one task to the shared suite adds four possible points to each run's value for
every rubric and 24 possible points to each cross-rubric value. It also changes the
suite, so a run over the enlarged suite is not comparable with a run over the earlier
suite. Version 1 never normalizes across unequal task populations, omits tasks, pairs
tasks independently, or compares category subsets.

### Exact per-rubric and cross-rubric semantics

`rubric_comparisons` contains exactly one entry for each rubric in ADR-0029 order. Each
entry contains exactly:

- `rubric`
- `reference`, the exact unchanged ADR-0034 rubric aggregation for that rubric
- `candidate`, the exact unchanged ADR-0034 rubric aggregation for that rubric
- `difference`, containing signed strict-integer `numerator` and strict-positive
  `denominator`

The source objects are preserved by identity. Their possible scores must be equal. The
difference numerator is exactly
`candidate.earned_score - reference.earned_score`, and its denominator is exactly their
shared `possible_score`, which is `4 × task_count`. The ordered pair therefore represents
the exact normalized ratio difference
`candidate earned/candidate possible - reference earned/reference possible` without
division. It is intentionally unreduced even when numerator and denominator share a
factor, so the denominator continues to prove the observed task scope.

`cross_rubric_comparison` contains exactly `reference`, `candidate`, and `difference`
with the same rules. Its difference numerator is the candidate cross-rubric earned score
minus the reference cross-rubric earned score, and its denominator is their shared
possible score, exactly `24 × task_count`.

A positive, zero, or negative numerator is exact arithmetic evidence only. The contract
does not call it improvement, equality of judgments, regression, better, worse, a
winner, a rank, a threshold result, a pass/fail judgment, or statistical evidence. It
defines no percentage, relative change, confidence interval, hypothesis test, effect
size, or significance claim.

The comparison validates the ordered run roles, complete source-suite equality, shared
task count, fixed rubric order, identity-preserved source records, equal denominators,
and every difference against its retained aggregations. A caller cannot construct valid
comparison evidence with missing, duplicated, reordered, copied, cross-suite, or
arithmetically inconsistent values.

### Lookup order, failure closure, and composition ownership

One application coordinator accepts explicit `reference_run_id` and `candidate_run_id`.
It validates them with the shared ADR-0019 run-ID rule in role order before storage
access. Invalid values return comparison-owned closed reasons
`invalid_reference_run_id` or `invalid_candidate_run_id`; if both are valid but equal,
`identical_run_ids` is returned before storage access.

The coordinator then calls the existing human-score aggregator exactly once for the
reference and, only after reference success, exactly once for the candidate. Any absent
sheet or closed storage failure passes through unchanged at the point it occurs; no later
lookup is performed. An aggregation-owned invalid-run failure after the coordinator's
shared validation is an invariant breach, not translated evidence. After both
aggregations succeed, a source-suite difference returns the comparison-owned
`incomparable_source_suite` failure carrying only the comparison identity, failed
outcome, reason, and the two explicit run IDs. No scores, task identities, suite
contents, or partial comparison cross a failure boundary.

The coordinator alone aligns the already ordered rubric records and constructs the
exact differences. Domain validators own invariant enforcement. An invariant breach
over accepted canonical aggregations is an unexpected exception, sanitized only at the
CLI boundary and never translated into fabricated comparison evidence.

The composition root owns production construction. It strictly resolves the repository
root, loads the existing configuration, requires the configured
`storage.benchmark_traces_path` to be an existing regular file before constructing
storage, and otherwise raises a dedicated sanitized human-score-comparison precondition
with code `missing_benchmark_trace_database` and the existing corrective action to run
`smc init`. It constructs both existing SQLite stores over that one database, the
existing storage coordinators, the ADR-0034 aggregator, and the comparison coordinator.
It performs no initialization, migration, diagnostics, write, model execution, or
network access.

### Separate CLI evidence and sanitized output

Comparison is exposed through a new command, not through either closed source contract:

```bash
smc benchmark compare-human-scores [PATH] \
  --reference-run-id REFERENCE_RUN_ID \
  --candidate-run-id CANDIDATE_RUN_ID \
  [--format human|json]
```

`PATH` defaults to `.`, both run-ID options are required and passed verbatim, and
`--format` uses the existing `human|json` output convention with `human` as the default.
Success exits 0. The JSON envelope contains command `benchmark compare-human-scores`,
status `compared`, and one `comparison` object containing the exact root evidence except
the two retained source aggregation objects. Each rubric entry includes both unchanged
source ratio records and its exact difference pair. The output writer keeps its existing
compact, recursively sorted-key JSON and one terminal LF behavior.

Human output deterministically presents the identity, ordered reference and candidate
run IDs, shared suite, baseline, exact checkpoint, task count, then the six rubric lines
in canonical order and one cross-rubric line. Each line presents the reference ratio,
candidate ratio, and signed difference as `numerator/denominator`. One terminal LF is
emitted. Neither representation is a
`canonical_user_prompt_only_human_scoring_report` version 1 document or a
`canonical_user_prompt_only_human_score_aggregation` version 1 object, and neither
changes those contracts.

`ExitCode` gains exactly `BENCHMARK_HUMAN_SCORE_COMPARISON_FAILURE = 10`. Invalid or
identical run IDs, absent completed sheets, invalid stored human evidence, unavailable
storage, and incomparable source suites exit 10. Failure output contains only command,
`failed` status, stable contract identity, closed outcome, closed reason, and the two
explicit ordered run IDs. The missing-database precondition also exits 10 and contains
only its code and corrective action. `ConfigurationError` retains exit 2; unexpected
exceptions retain exit 1 and the existing `--debug` re-raise behavior.

No failure output contains a score, task ID, task count, rubric name, aggregate,
difference, suite content or ID, prompt, expected evidence, model output, submitted or
stored bytes, database path, SQLite detail, checkpoint configuration, source path, or
exception text. No partial comparison is emitted.

### Boundaries

Version 1 adds no authentication, scorer identity, signature, timestamp, note,
lifecycle, retention, correction, replacement, supersession, correction time,
threshold, pass/fail judgment, ranking, statistical significance, report inclusion,
stored comparison, schema, migration, configuration field, diagnostic check, or model
execution.

The comparison domain, coordinator, composition, and CLI do not import, load,
construct, calculate, compare, or combine any `BenchmarkRetrievalObservation`,
`BenchmarkRetrievalScore`, `BenchmarkRetrievalScoreSet`, retrieval aggregation,
retrieval comparison, or automated scorer result.

## Constraints

- ADR-0019 through ADR-0034 remain unchanged; this decision consumes their accepted
  identity, ordering, source, lookup, persistence, configuration, diagnostics, and CLI
  conventions without reopening them.
- `canonical_user_prompt_only_human_scoring_report` version 1 and
  `canonical_user_prompt_only_human_score_aggregation` version 1 remain byte- and
  semantics-unchanged. Comparison inclusion in any report requires a later report
  contract decision.
- Tests use storage doubles or temporary SQLite databases and temporary workspace
  configuration only, with no model execution or real network access.
- This decision adds no code. The comparison domain model, coordinator, composition
  builder and precondition, CLI command and exit code, and unit, integration, and
  acceptance tests are the next slice.

## Consequences

Positive:

- two persisted human judgments over the same complete suite gain an exact reproducible
  difference while both authoritative aggregation chains remain inspectable
- ordered roles make the sign stable, and the shared unreduced denominator preserves
  the exact task and rubric scope
- same-suite validation prevents normalized ratios from disguising different task
  populations
- a separate command exposes comparison without silently changing either accepted
  source output

Negative:

- runs over different suite contents or task counts cannot be compared by version 1,
  even when their rubric names and apparent percentages match
- consumers must interpret the signed exact difference themselves because the contract
  deliberately supplies no winner, rank, threshold, or significance judgment
- comparing two runs performs two complete completed-sheet reconstructions through the
  existing authoritative storage seam
- reports containing this comparison require a separate later decision
