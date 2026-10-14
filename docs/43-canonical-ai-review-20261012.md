# Complete canonical AI review — 2026-10-12

All 24 frozen canonical tasks have a source-grounded AI review. The validated report covers
96 attempt coordinates: 85 retained answers and 11 missing outcomes, grouped into 93 distinct
task/answer cases. Missing answers remain unscored. The 576 human score cells remain null;
this report does not close human Phase 5 acceptance.

The complete artifacts are under `.smc/experiments/solar-ai-evaluation-20261010/`:

- `canonical-assessment-complete-20261012.json`: copied criterion judgments, rationales,
  corrections, source hashes and evaluator disclosures from all 24 task reviews.
- `canonical-report-complete-20261012.json`: validated against the frozen suite, four sheets
  and protocol by `scripts/evaluate_pilot_answers.py report`.
- `canonical-summary-complete-20261012.json`: descriptive aggregates with availability separate.
- `progress-audit-20261012-canonical-complete.json`: all source hashes and original bindings
  verified; this earlier progress snapshot precedes report assembly, so its report-complete flag
  remains false. The complete assessment/report/summary above supersede that status.

## Descriptive results

Five equally weighted criteria score each retained answer from 0 to 4: correctness, coverage,
grounding, feasibility and risk awareness. The total maximum is 20; there is no pass threshold.

| Baseline | Retained / attempts | Missing | Retained mean / 20 |
| --- | ---: | ---: | ---: |
| A: prompt only | 24 / 24 | 0 | 8.96 |
| B: AGENTS.md | 17 / 24 | 7 | 0.00 |
| C: manually selected files | 22 / 24 | 2 | 16.55 |
| D: canonical SMC packet | 22 / 24 | 2 | 15.68 |

All 17 retained B outputs only announced investigation; their delivered content scores zero.
Their seven missing outputs have null quality, not zero. Four retained C answers were truncated
and assessed as delivered. These are descriptive, exposed AI judgments on one frozen run with
incomplete serving provenance, not blinded results or evidence of causal baseline superiority.
Canonical D is the frozen lexical packet; it is distinct from the current production live planner.

## Last two task findings

The CSV parser already identifies duplicates by `Instant`, so repeated autumn clock labels with
different offsets are distinct valid points. The actual limit is 100,000 rows, not a fixed 96-slot
day. Validation errors reject the whole import before mutation; valid sparse files can replace a
local day. Two bounded regression candidates merit separate Solar work: a malformed first
three-column timestamp can be swallowed as an optional header, and grid validation checks epoch
seconds without rejecting nonzero fractional nanoseconds. Neither warrants new partial-commit,
quarantine, full-day coverage or UI contracts. No Solar code was changed.

The period task exposes a concrete weekly budget candidate: from Sunday 2024-03-10 through
inclusive 2043-05-08, the 6,999-day estimate is 1,000, while Monday-aligned generation produces
1,001 starts. Extend `TimeSeriesUtilTest` with this near-limit case, then use alignment-aware
bounded counting before the query if reproduced in the actual utility. Avoid allocating an
unbounded list to decide whether the budget is exceeded.

Java `ZonedDateTime.plusHours` and `plusMinutes` operate on the instant timeline, so current
subdaily stepping retains the repeated autumn hour. This is supported by the
[Java 21 documentation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZonedDateTime.html#plusHours(long)).
The isolated `.smc/PeriodArithmeticProbe20261012.java` checks the matching arithmetic:
Belgrade 2026-03-29 gives 92 quarter-hour / 23 hourly starts and 2026-10-25 gives 100 / 25.
This probe is not execution of Solar classes, SQL or an endpoint. At the current 1,000-point
budget, accepted 10-day quarter-hour and 41-day hourly modern Belgrade windows retain margin
even across one autumn transition; approximate count alone does not prove a subdaily breach.

The chart's fixed 96-point day domain, wall-hour ticks and clock-derived `nowIndex` are a separate
display candidate. Test timestamps and rendering before changing them. A strict API-length
equals chart-domain guard would reject valid DST responses and can reject `allTime` history,
whose full monthly series differs from the current-year display domain.

## Remaining autonomous work

The subsequent [complete live semantic report](44-live-semantic-review-20261012.md) and
[user testing package](45-user-testing-package-20261012.md) now close the AI evaluation and
handoff work below. The six-review snapshot remains preserved as intermediate history.

Assess all 24 retained plans from the production repair-cap run against these source findings,
validate that separate live semantic report, resolve any justified general SMC defects, and
prepare consolidated recommendations and a concrete user testing package. The latest live run
remains 13 schema/citation-valid and 11 invalid plans, with 35/36 required paths. Structural
validity does not establish semantic quality.

The first six live semantic reviews are now recorded separately under that run's
`semantic-reviews/`; 18 remain. `semantic-audit-first6-20261012.json` under the canonical AI
evaluation verifies the completed canonical report, unchanged copied judgments, source hashes
and all six live artifact bindings. No partial live baseline comparison is presented.

The reviewed live availability plan has valid citations but confuses forecast coverage with the
communication denominator. The forecast-resolution plan proposes a guard already implemented,
and the active-alarm plan hypothesizes missing error handling and null preservation that already
exist. These findings support investigating evidence excerpt selection and claim relevance;
they do not justify relaxing exact citation validation or adding a new unmeasured prompt patch.

Production code was unchanged during this review; the previously completed full checks remain
1,931 passing tests, 15 Windows skips and 192 identical canonical preparations. No commit or push.
