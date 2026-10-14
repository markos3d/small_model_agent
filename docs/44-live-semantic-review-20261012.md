# Complete production live AI review — 2026-10-12

All 24 final production live outputs have been read and assessed against the pinned Solar
sources. The validated separate report is
`.smc/experiments/solar-live-expansion-repair-cap-20261010/semantic-report-complete-20261012.json`.
It embeds criterion rationales, corrections, final plan/answer hashes and verified source
review references. AI judgments do not fill human score cells or close Phase 5 acceptance.

## Results

The live run retains 24 raw outputs; 13 pass exact schema/citation validation and 11 remain
incomplete. Content assessment includes rejected raw text for diagnosis, but that text is
not a usable delivered proposal. No semantic pass threshold is defined.

| Assessed content | Count | Descriptive AI mean / 20 |
| --- | ---: | ---: |
| All retained final raw text | 24 | 13.46 |
| Structurally valid final proposals | 13 | 14.31 |
| Structurally rejected raw text | 11 | 12.45 |

Five criteria remain equally weighted from 0 to 4. For all raw outputs, mean correctness is
2.33, coverage 3.04, grounding 3.25, feasibility 2.21 and risk awareness 2.63. These exposed
AI scores describe this run; they do not establish production acceptance, causal improvement
or superiority over the frozen canonical D. All first requests and answers match the earlier
pre-cap batch, so the repeats are not independent samples.

## What the source review changes

Valid citations can accompany an incorrect conclusion. The availability plan confuses the
forecast plant-count denominator with communication poll-slot availability. The period plan
miscounts inclusive three-day examples and recommends constructing an unbounded list before
checking the budget. The open-tail migration proposes automatic latest-wins cleanup that can
lose historical effective pricing. The threshold endpoint plan misses the
`ALARMS_CREATE OR MONITORING_CREATE` permission expression.

Other proposals duplicate existing behavior: alarm acknowledgement already catches errors
and preserves null, forecast resolution already has a backend guard, keyboard focus already
has a global rule, and revenue readouts already distinguish null from zero. Import retry
misidentifies the picker reset; the actual file signal is cleared immediately on submission.
All concrete corrections are preserved in the individual review files rather than silently
rewriting the model answers.

## Context diagnosis and SMC decisions

`excerpt-coverage-diagnostic-20261012.json` checks five manually selected diagnostic ranges
against the actual last-round messages. In those messages, the active-alarm handler (10 lines),
availability SQL body (36 lines), existing forecast guard (4 lines), and import-submit body
(6 lines) contribute **zero** lines despite their files being selected. The global focus reset
file is absent. These are inspected examples, not a new general benchmark score. They explain
why file-path coverage alone is insufficient, without proving that a particular replacement
excerpt algorithm improves model answers.

The retained production repair-cap fix is justified and implemented: after appending repair
feedback, generation uses positive remaining caller/server capacity up to the configured
ceiling. Per-attempt output limits are observable; truncated or invalid results stay incomplete.
The full checks remain 1,931 passing tests and 15 Windows skips, with 192 identical canonical
preparations. The three-task source-fragment feedback trial was measured, rejected and reverted.

Keep the strict validator, versioned canonical benchmark and tested live retrieval/runtime.
Do not relax quote checks, insert expected Solar paths, or deploy a new prompt/excerpt change
based only on these exposed scores. The next measured SMC improvement should target complete
relevant implementation bodies within the existing token budget, with fixtures outside this
inspected suite and separate live evaluation. Semantic services are optional and currently
unconfigured; a new service dependency is not required to deliver the current scope.

## Bounded Solar recommendations

These are separate source-grounded recommendations; the evaluation did not edit Solar:

1. Reproduce company-specific revenue recomputation deleting another company's rows through
   the stale DELETE without a company predicate; preserve null-company all-fleet behavior.
2. Correlate admitted price writes and alarm/threshold outcomes with scope generation and
   operation ownership, including A-to-B-to-A, delayed dialog/file work and concurrent outcomes.
3. Characterize CSV first-line header swallowing and fractional-nanosecond grid validation.
4. Reproduce the weekly Sunday/6,999-day estimate of 1,000 versus 1,001 aligned starts; use
   bounded alignment-aware counting if the actual utility test confirms it.
5. Audit legacy open-tail and dual-scope rows before additive constraints, preserving effective
   pricing, ownership, writer compatibility and data-safe rollback.

Populate real database fixtures and render actual chart/focus interactions before claiming
runtime defects. Existing mock/source evidence does not prove database concurrency, endpoint
status mapping or browser behavior.

The [user testing package](45-user-testing-package-20261012.md) provides concrete commands,
review cases and preserved answers. Human empirical acceptance remains a later separate step.
