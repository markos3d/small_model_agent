# ADR-0053: Contextual human-score reporting and cross-baseline comparison

## Status

Accepted for additive Phase 5 human-only reporting and exact aggregation of contextual
completed scoring sheets, plus exact comparison and deterministic comparison reporting
across distinct baseline namespaces. Existing version 1 `user_prompt_only` evidence and
commands remain unchanged.

## Context

ADR-0033 through ADR-0036 define read-only human reports, exact unreduced aggregations,
ordered comparisons, and comparison reports only for `user_prompt_only`. ADR-0052 adds
completed contextual sheets keyed by `(baseline_identity, run_id)` for `agents_md`,
`manually_selected_files`, and `smc_context_packet`. The same run ID may validly occur in
several baseline namespaces, so run ID alone cannot identify a contextual report,
aggregation, or comparison source.

The four baselines use the same six ordered rubric dimensions and the same pinned model
checkpoint, but their immutable completed-sheet and trace-document lineages are
deliberately distinct. Widening an existing version 1 `user_prompt_only` identity to
cover contextual evidence would reinterpret accepted documents. Persisting derived
reports or aggregates would create another authority for values that can be projected
exactly from immutable completed sheets.

## Decision

### Additive contextual reports and aggregations

`canonical_contextual_human_scoring_report` version 1 is the human-only report identity
for one contextual completed sheet. It is identified by an explicit contextual
`baseline_identity` and `run_id`, retains the exact completed sheet by identity, and
presents only the report identity, baseline, run, suite, pinned checkpoint, and the
canonical ordered task IDs, categories, and six exact integer scores. It contains no
aggregate, scorer, provenance, prompt, expected evidence, model output, contextual
input, runtime evidence, submitted bytes, or stored document.

`canonical_contextual_human_score_aggregation` version 1 is the exact aggregation
identity for that same coordinate. It retains the exact completed sheet by identity and
contains the baseline, run, suite, pinned checkpoint, positive task count, six ordered
per-rubric earned/possible pairs, and one cross-rubric pair. Each rubric denominator is
exactly `4 * task_count`; the cross-rubric denominator is exactly
`24 * task_count`. Pairs are never divided, rounded, reduced, or interpreted as grades,
thresholds, or pass/fail judgments.

Both projections perform one lookup through the ADR-0052 storage coordinator in the
explicit baseline namespace. They add no stored table, document, schema migration,
configuration, diagnostic, timestamp, lifecycle, correction, or model execution.

### Ordered cross-baseline source coordinates

`canonical_cross_baseline_human_score_comparison` version 1 compares two ordered source
coordinates:

1. `(reference_baseline_identity, reference_run_id)` is the subtraction reference.
2. `(candidate_baseline_identity, candidate_run_id)` is the candidate.

The baseline identities must be distinct. Run IDs need not be distinct: the expected
empirical shape may use the same run ID once in each baseline namespace. Swapping the
coordinates creates a different comparison and negates every difference numerator.

The comparison supports all four accepted baseline identities. For `user_prompt_only`,
it consumes the existing unchanged
`canonical_user_prompt_only_human_score_aggregation` version 1 as its authoritative
source. For B-D, it consumes the new contextual aggregation. It never converts a
`user_prompt_only` completed sheet into a contextual type, widens an existing identity,
or changes an existing report, aggregation, comparison, comparison-report, storage, or
CLI contract.

The comparison retains both source aggregation objects unchanged by identity. Its public
evidence contains its identity, both ordered coordinates, shared suite ID, pinned
checkpoint, shared task count, six ordered rubric comparisons, and one cross-rubric
comparison. Each comparison retains the exact source earned/possible records and a
signed `candidate - reference` numerator over the shared unreduced denominator.

### Exact comparability

Two sources are comparable only when all of the following hold:

- their complete canonical `BenchmarkSuite` values are equal, proving the same suite
  identity, tasks, task IDs, task order, categories, prompts, repository revisions, and
  expected evidence;
- both use exactly `unsloth/Qwen3.8-27B-NVFP4` at immutable Hugging Face Git revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`;
- their positive task counts are equal and match the complete suite;
- their six rubric identities occur in the accepted order; and
- every corresponding possible-score denominator, including the cross-rubric
  denominator, is exactly equal.

A baseline collision fails as `identical_baseline_identities`; an invalid source run ID
fails in its ordered role; and any suite, task-count, checkpoint, rubric-order, or
denominator mismatch fails as `incomparable_source_evidence`. No partial scores,
aggregates, suite evidence, or rejected identifiers cross the failure boundary.

The application comparator validates both coordinates before lookup, loads the reference
aggregation first, stops on failure, then loads the candidate exactly once. It owns
source selection by baseline and the comparison arithmetic; the two existing aggregation
modules remain the authority for their own score sums.

### Deterministic comparison report and CLI

`canonical_cross_baseline_human_score_comparison_report` version 1 retains one accepted
cross-baseline comparison unchanged by identity and adds no calculation. Its
deterministic output presents the comparison identity, ordered source coordinates,
shared suite, pinned checkpoint, task count, six rubric lines, and cross-rubric line.

The additive commands are:

```text
smc benchmark report-human-scores-contextual [PATH] --baseline agents_md|manually_selected_files|smc_context_packet --run-id RUN_ID [--format human|json]
smc benchmark aggregate-human-scores-contextual [PATH] --baseline agents_md|manually_selected_files|smc_context_packet --run-id RUN_ID [--format human|json]
smc benchmark compare-human-scores-cross-baseline [PATH] --reference-baseline user_prompt_only|agents_md|manually_selected_files|smc_context_packet --reference-run-id RUN_ID --candidate-baseline user_prompt_only|agents_md|manually_selected_files|smc_context_packet --candidate-run-id RUN_ID [--format human|json]
smc benchmark report-human-score-comparison-cross-baseline [PATH] --reference-baseline ... --reference-run-id RUN_ID --candidate-baseline ... --candidate-run-id RUN_ID [--format human|json]
```

They reuse exit-code families 8, 9, 10, and 11 respectively. Exit codes 1 through 14
are neither added to nor renumbered. Configuration failures retain exit 2 and unexpected
failures retain exit 1 with the existing debug behavior. Missing benchmark database
preconditions use the existing sanitized code and corrective action for the matching
family.

Success output contains only the accepted public score/report evidence. Failure output
contains only command, failed status, stable closed contract/outcome/reason values, and
accepted safe baseline coordinates; it never emits credentials, authentication proofs,
digests, resolved paths, rejected IDs, filesystem, adapter, exception, or host evidence,
prompts, model outputs, contextual inputs, immutable documents, task scores, aggregates,
suite IDs, or partial comparisons.

### Provenance separation

Scorer provenance remains a separate ADR-0039/ADR-0052 report lineage. Human-score
reports, aggregations, comparisons, and comparison reports do not load, infer, retain,
join, or display scorer identity or provenance. Authentication remains a submission
precondition only and is not a comparability condition.

## Consequences

- All four baselines can participate in one exact comparison without reinterpreting any
  existing version 1 `user_prompt_only` identity.
- A shared run ID across distinct baseline namespaces is a valid and expected comparison
  shape, while selecting the same baseline on both sides fails closed.
- Complete-suite equality and exact denominators prevent normalized ratios from hiding
  different task populations or rubric scope.
- Reports, aggregates, comparisons, and comparison reports remain deterministic read-only
  projections; benchmark SQLite schema version 5 remains sufficient.
- The new modules have small baseline-aware interfaces while storage verification,
  aggregation arithmetic, comparability, and sanitized failure closure remain local to
  their owning implementations.
- No scorer identity appears beside score evidence, so provenance must be requested
  separately when needed.

## Rejected alternatives

- **Widen existing `user_prompt_only` version 1 identities.** This would reinterpret
  accepted evidence and commands.
- **Identify a comparison source by run ID alone.** The same run ID can exist in several
  baseline namespaces.
- **Require distinct run IDs.** That would reject the intended same-suite-run naming
  across baseline namespaces without improving comparability.
- **Allow same-baseline comparison in the new contract.** The existing
  `user_prompt_only` comparison already owns its version 1 same-baseline use case; the new
  interface is specifically for distinct baseline namespaces.
- **Compare only suite IDs, task counts, or displayed ratios.** None proves identical task
  evidence, order, checkpoint, and rubric scope.
- **Copy `user_prompt_only` scores into a contextual aggregation.** The unchanged
  aggregation is already the authoritative deep module for that lineage.
- **Persist derived projections or join scorer provenance.** Neither is needed for exact
  calculation, and both would create avoidable authority and disclosure concerns.
