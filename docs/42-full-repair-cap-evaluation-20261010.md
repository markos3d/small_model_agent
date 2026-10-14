# Full retained repair-cap evaluation — 2026-10-10

The current production planner completed the unchanged 24-task Solar expansion with
**13 schema/citation-valid plans and 11 citation-invalid plans**. This is a complete
structural measurement, not a completed semantic review or human acceptance.

The later [complete live semantic review](44-live-semantic-review-20261012.md) now assesses
all 24 outputs against actual sources. The [testing package](45-user-testing-package-20261012.md)
provides the consolidated recommendations and local review artifacts; human acceptance remains open.

## Result and evidence

The separate bundle is `.smc/experiments/solar-live-expansion-repair-cap-20261010`.
It uses the approved internal model, explicit no-thinking, 32,768-token caller window,
8,192-token configured output ceiling, two evidence rounds and one opt-in repair.
Source hashes include the validator and production bootstrap, and remain unchanged.
The rejected source-fragment feedback candidate is absent from this run.

All 24 tasks produced retained plans and durable sessions. Mechanical audit verifies
request byte hashes, prompt digests, actual request output caps, returned content/usage and
positive window constraints. Every session round-trips exactly through `smc review`.
Both Solar source trees, configuration and bound canonical human scoring sheets are
unchanged. No Solar changes were implemented during these plan evaluations.

| Observation | Before repair-cap correction | Retained correction |
| --- | ---: | ---: |
| Structurally valid plans | 11/24 | 13/24 |
| Citation-invalid plans | 13/24 | 11/24 |
| Required path occurrences retained | 35/36 | 35/36 |
| Observed API prompt tokens | 1,000,743 | 1,312,709 |
| Observed generated tokens | 72,637 | 92,925 |

Host-validation and price-entry-range-validation are the two changed terminal outcomes.
Fourteen tasks used their bounded repair; twelve repairs used reduced output caps,
ranging from 5,809 to 7,681 tokens, and two used the full 8,192 ceiling. Additional
repair calls explain additional observed usage, without establishing a semantic-quality
improvement. The period API utility remains the single missing required path occurrence.

All 24 first generation requests and first answers are byte-identical to the earlier full
batch. These are matched repeated observations of inspected tasks, not independent samples,
an unseen holdout or statistical evidence of general improvement. Failed repairs are retained;
the validator still rejects wrong source lines and nonliteral quotes.

Audit artifacts within the bundle:

- `mechanical-audit.json`: actual request/answer/budget checks for all tasks.
- `session-content-audit.json`: exact 24-session artifact comparisons and source/config/sheet checks.
- `matched-comparison.json`: terminal transitions, individual repair caps, repeated observations
  and explicitly partial AI review counts.

## Source-grounded AI review progress

As verified on 2026-10-12, twenty-two canonical task reviews cover 88 original attempt
coordinates: 77 retained answers and eleven missing answers, represented by 85 grouped cases.
Each retained answer has five
reasoned criterion scores, corrections and actual source digests. Missing quality scores stay
null; progress announcements without a plan receive zero. These AI judgments remain separate
from the canonical human sheet and do not close Phase 5.

The new reviews establish useful corrections for future implementation plans:

- Weather endpoint tests need the actual `MONITORING_CREATE` authority, not a literal
  `MONITORING_WRITE` authority or the incorrect dotted label from the evaluator's preliminary
  notes. The correction is disclosed while original notes remain preserved. Calibration is a
  getter-only projection interface; proposed constructor/setter fixtures are invalid. Preserve
  closed historical forecasts while allowing the existing open-slot reissue policy.
- Power-curve service already uses half-open current-bucket containment, preserves non-null
  measured values and keeps instantaneous getters out of kWh. Start with additional null/zero,
  boundary and consumption tests. Existing wall-clock tests warrant deterministic time handling
  and real DST slot counts before adding hypothetical production guards.
- CSV retry should retain the component-local File on failure/cancellation. A success observer
  must consume a newly changed tick for the matching submitted file: checking only `tick > 0`
  can clear a later submitted file after an earlier success. Add success-then-failure and
  replacement-during-upload scenarios, preserving picker reset and rejection rendering.
- Threshold inheritance keeps device enabled/provenance independent from the numeric source.
  A surviving company rule with a null numeric value still supplies enabled and company ruleId;
  only its number falls back to the code default. The backend already supplies inherited display
  values using device plant context, so verify that path before proposing a fix.
- Price entry already permits an absent end date, accepts a same-day range, and treats zero
  or negative prices as supplied values. Reset follows a new successful `savedCount`, not
  initial state. Plans that require an end date or add currency/negative-price rejection
  would change the existing contract.
- Open-tail correction preserves carried prices before the replacement window and recomputes
  through today when closing a prior tail affects later days. Independent closed prices outside
  the replaced window can remain; a blanket claim that all later rows become unpriced is wrong.
  A bounded-delete interaction with an earlier open tail remains a separate policy/regression
  candidate, not a reproduced database defect.
- The migration must preserve both the exact 15-minute width of closed rows and effective
  carried pricing. Closing a duplicate at an arbitrary later tariff start violates the existing
  CHECK; merely closing it after 15 minutes can lose carried history unless materialized.
  JPA object/saveAll order does not prove close-before-insert SQL order. The proposed unqualified
  `createIndex where` attribute is also absent from the declared Liquibase 4.6 schema, as checked
  against the [official versioned XSD](https://raw.githubusercontent.com/liquibase/liquibase/v4.6.2/liquibase-core/src/main/resources/www.liquibase.org/xml/ns/dbchangelog/dbchangelog-4.6.xsd).
  The downloaded schema and its hash are retained under the AI bundle's `external-evidence`.
- Calibration SQL requires current/next device buckets exactly 15 minutes apart, healthy-day
  membership and slot GTI of at least 50 W/m². The service applies the seven-sample floor,
  median smoothing and nearest-slot fallback before the plant fallback. Both producer and
  consumer deliberately use UTC slot keys; a non-UTC application zone alone proves no defect.
  Seeded database filter tests add evidence beyond the current empty-window SQL smoke checks.
- Forecast resolution already rejects unsupported values with HTTP 400; PT15M preserves kW
  and P1D integrates quarter-hour power into kWh. Coverage counts plants, not points. Keep
  day/week and past/current-offset policy, existing null/zero behavior and all-null hiding.
  A frontend supported-type/response guard and negative API/store tests are bounded candidates;
  guessed runtime enum syntax cannot be used for the actual TypeScript union.
- The plant revenue chart already preserves real zero and nullable gaps, uses the same readout
  builder for desktop and touch, and has loading/data/empty template branches. A clearer localized
  unavailable/no-price label is a bounded improvement, with actual rendered pointer checks for
  null slots. The stat strip deliberately uses backend totals independently of chart data;
  hiding those totals because every plotted value is null would change that contract. Existing
  string-valued readout rows can express the text without a new shared status model.
- A small report refactor should stay in `series-report.util.ts`, preserving four builders,
  two dispatchers, scope-specific arithmetic and backend-owned totals. Existing private helpers
  already factor averages, peaks, nullable sums, shares and chart points. Additional private
  label/stat/savings extraction is conditional on clarity benefit; it does not justify a generic
  report engine, new modules, casts, scope merging or altered timestamp behavior.
- Production report builders read companion arrays by index and can misassign deliberately
  shifted fixtures. Normal endpoints, however, use the same `TimeSeriesUtil.densify` grid, and
  `ReportsStore` requests one common query for its pair. The documented API contract also mandates
  dense slots with null gaps. Missing readings therefore do not establish a production alignment
  bug. Start with paired contract tests, including DST. If defensive lookup is justified, retain
  the energy row driver and plant revenue fallback, compare resolution as well as full instant,
  and define duplicate/invalid input behavior. Do not add a timestamp union or resampling grid.
- Threshold CRUD already gives 404 for missing companies and foreign/missing rule update/delete
  with a valid body. Create rejects foreign plant/device ownership with 400; success remains
  201/200/204. Update validates the payload before finding the rule, so invalid foreign-rule
  updates can give 400. Test with actual enum values and `ALARMS_CREATE` or `MONITORING_CREATE`,
  not the `Access.THRESHOLDS_WRITE` expression name as an authority. Valid JSON is needed to
  isolate method security from argument-binding errors. No company-specific permission model
  or repository rewrite is established by the inspected source. The evaluator's preliminary
  privilege-file pointer was corrected to `AuthoritiesPrivilegeConstants` in the retained review.
- The threshold migration must allow both-null company scope, plant-only and device-only scope,
  and forbid only dual IDs with `CHECK (plant_id IS NULL OR device_id IS NULL)`. Keep all three
  current partial unique indexes. Existing device uniqueness already includes dual rows, so
  clearing their redundant plant ID does not create a new device uniqueness conflict on a valid
  deployed schema. Audit actual parent/company and preserve data/provenance before cleanup.
  Proposed `addConstraint`/`dropConstraint` XML elements are absent from the declared official
  4.6 XSD; use supported SQL changes and explicit rollback. That separate schema inspection is
  retained in `external-evidence/liquibase-scope-schema.json` against the same official XSD linked
  above. `NOT VALID` already checks new and updated rows before validation, so legacy update
  compatibility and deployment order need proof. Schema rollback should not silently restore
  old scope data over later writes.
- Threshold writes already reload server truth after success and failure. Add a store-owned
  generic error key through `AlarmsThresholdsVm` and a presentational banner; a successful GET
  must preserve the failed-write message. Keep `mergeMap` concurrency, virtual default creation,
  inherited null toggles and unknown/default no-op behavior. Scope generation and admitted
  operation ownership need controlled response-order tests, including A-to-B-to-A, so a late
  success cannot erase a newer failure. Clear previous-company threshold collections while the
  new GET is pending. A proposed pending counter incremented on every intent would stick on
  no-op paths; increment only admitted commands if needed. The claimed failed-load zero-summary
  bug is not proved: `thresholdSummary` maps `alarmTypes`, which the failure reducer also clears.
- Communication availability already excludes pre-commission time from each collector's expected
  interval, counts distinct 900-second poll buckets, caps each ratio and averages collectors.
  It is not a binary count of plants that ever reported. No collector yields absent/null;
  a silent collector with positive expected time yields zero. `DashboardService` clamps the
  end to now and still invokes the query for a fully future window; SQL removes nonpositive
  expectations. Seeded Timescale tests are the bounded next step. The evaluator corrected an
  erroneous preliminary no-query assumption and an incorrect NOT NULL assumption about reading
  company stamps. The actual reading column is nullable, so NULL-stamp exclusion is a valid
  fixture. The full previous review and its correction are retained under
  `amendments/availability-company-nullability-20261012.json`; criterion scores did not change.

## Source-grounded Solar recommendation: late price-write completion

`EnergyPriceStore` captures a plant before save/import, but its terminal events carry no
originating scope. A late success can change the current company's preview day, increment
`savedCount` and trigger a reload; a late failure can display the previous company's rejection.
The asynchronous file peek and pending confirmation can also proceed after a company change.

The bounded recommendation is an admitted-operation reference with plant and scope generation,
checked before HTTP subscription, after file/dialog work, before toasts, and at reducer/reload
boundaries. Test A-to-B and A-to-B-to-A, both result outcomes, confirmation/peek delays,
discarded double submission and recovery. Preserve confirmation conditions, fresh same-scope
server reloads and `exhaustMap` double-submit protection. Busy cleanup must belong to the
admitted operation: unconditional stale cleanup can clear a newer write if context cancellation
allows overlap. Unsubscribing cannot prove rollback of a request already processed by the server.
This is a source-grounded recommendation, not an implemented or runtime-reproduced Solar fix.

## Adjacent Solar recommendation: revenue write isolation

`RevenueRepository.UPSERT_PLANT_WINDOW_SQL` has a source-grounded defect candidate: the
`stale` DELETE applies the optional plant and time predicates, but lacks a company predicate.
For a company-specific fleet recompute, its `curve` contains only that company's rows, so
another company's rows in the window can satisfy NOT EXISTS and be deleted.

This is a high-priority recommendation for a separate Solar regression. Seed revenue for
companies A and B in the same window; invoke `upsertPlantWindow(from, to, A, null)` and
assert every B row remains unchanged, including values and timestamps. Also preserve the
intentional all-company invocation with null company and plant. If reproduced, scope the
DELETE consistently with the requested company while keeping the existing atomic upsert and
stale-removal behavior. This evaluation did not execute the populated database reproduction
or modify Solar production code. Existing RevenueCurveIT only proves the empty schema path.

## Remaining work

The [complete canonical AI report](43-canonical-ai-review-20261012.md) covers all 24 tasks
and validates the frozen answers, source hashes and protocol. The earlier twenty-two-task
section above is retained as progress history. All 24 latest live plans now have the
[separate complete semantic report](44-live-semantic-review-20261012.md), consolidated
recommendations and a [concrete user testing package](45-user-testing-package-20261012.md).
The remaining human acceptance work is separate from these completed AI reviews.
The retained production correction already passed the documented full checks (1,931 tests,
15 Windows skips); this turn changed evaluation artifacts and documentation, not production code.
