# Solar technical pilot tasks

These three drafts were prepared and reviewed by the assistant against production code on
2026-09-07. The user-authorized technical pilot ran without waiting for human curation;
human acceptance is still required before calling this human-curated evidence. None is a human score or
an assertion that a reported defect exists. Only three of the eleven roadmap task
categories are covered; this is a workflow pilot, not the final 20–30-task benchmark.

Target: the approved `C:/workspace/qwen-worktree` checkout at
`6574cd7c7bc06782aca6427982f6bccce65df740`. Draft JSON requires canonicalization before CLI
loading; see [the workflow guide](../../20-benchmark-preflight-and-pilot.md).

- `suite.draft.json`: prompts and candidate retrieval ground truth.
- `manual.draft.json`: independently listed candidate source files, preserving supplied
  order; human curation remains pending. The runtime never derives these from ground truth.
- `smc-plan.draft.json`: explicit intents and constant budgets, with Spring 3.3.9 from
  `pom.xml` and Angular 21 from repository instructions. No knowledge or approved-pattern
  ground truth was established; empty expected lists do not establish their absence.

The updated plan uses 131,072 total tokens and a 32,768 generation reserve for each task,
matching the inspected endpoint limit and fixed canonical generation allowance. Offline
A–D preparation now passes twice with identical messages. This does not validate model
quality or prove that the legacy tokenizer matches the serving installation.

## Reviewer notes — never include in model context

**availability-window-audit**: `PlantCurrentViewRepository.getPlantAvailability` counts
distinct polling buckets over a half-open window, bounds availability at 1, handles startup
dates and averages per collector. `DashboardService.windowAvailability` clamps the end to
now. Inspect denormalized reading company ownership, active/deleted scope, no-collector
null versus never-reported zero, and partial-window behavior. A strong answer identifies
what already exists and proposes tests rather than assuming these safeguards are missing.

**threshold-inheritance-audit**: `ThresholdRuleResolver.resolve` separately chooses the
most specific enabled/provenance rule and the first non-null numeric threshold.
`inheritedThreshold` supports the display path used by `AlarmThresholdService`.
Review deletion, fallback, metric/device applicability and scope isolation. Do not assume
a null numeric override also inherits enabled state or that the frontend should resolve
the chain. Check metric code defaults in `ThresholdMetric`.

**threshold-write-failure-state**: `AlarmsStore` currently reloads thresholds after both
write success and failure. Failed reads preserve `null` collections; `switchMap` controls
reload cancellation. `alarmsPageEvents` and `alarmsApiEvents` define the event boundary.
Inspect how the threshold component receives state before assessing new feedback bindings.
An acceptable plan preserves server truth, distinguishes empty from unavailable, considers
company changes during in-flight writes, and proposes observable regression tests.

The manual lists intentionally contain supporting files beyond the candidate required
paths. Required-path precision therefore counts some useful supporting files outside its
ground truth; human review must decide that ground truth before accepting human-curated
measurements. This technical pilot used frozen assistant candidate lists. The two
explicit forbidden mock paths are examples known to exist, not a complete mock/Storybook
inventory. Do not claim zero leakage coverage for every possible unsafe artifact.

## Executed v2 and expansion

Current draft suite ID is `solar-technical-pilot-20260907-v2`. Before any generation,
the frontend C selection gained the parent component, its template and the page view-model
file so the bindings could be checked. Original local pilot artifacts were retained.
The prompts and minimal required-path lists were unchanged.

The two A–D repetitions produced 24 attempts, 20 HTTP-200 answers and four timeouts.
All six B answers attempted unavailable tools. Two separate 360-second timeout diagnostics
returned the missing request types without changing their messages. Human scores remain
blank. See [full results and review instructions](../../22-solar-technical-pilot-results.md)
and the [24-task expansion](../solar-expansion/README.md). Reviewer notes above are never
model input; candidate ground truth is still subject to human review.
