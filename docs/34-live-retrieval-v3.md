# Live planning retrieval v3 — 2026-10-08

This continues the six omissions recorded in [retrieval v2](33-live-retrieval-v2.md).
The same 24-task, prepare-only replay now finds **33/36 required path occurrences**,
up from **30/36**, with the unchanged cap of 16 files per task (384 selections total).
No previously found required path occurrence was lost.

## Reproductions and changes

- The query's four-character minimum discarded explicit `CSV`. Short uppercase
  identifiers of two or three characters now survive tokenization and grounding.
- `price-import` became two generic words. Hyphenated names matching eligible indexed
  paths are retained as explicit identifiers, with the same weighting and bounded anchor
  priority as underscore identifiers. Names found only in excluded paths do not qualify.
- Neutral SQL migration files were rejected even for an explicit migration request.
  A separate `planning_source_eligibility` policy admits safe migration evidence only
  in the original task's fixed migration/schema scope. It is applied before source reads
  and again before hybrid retrieval or external semantic calls. Production pattern
  approval policy and canonical benchmark hard filters are unchanged.
- Source matching did not split `energy_price` into words or `CSVParser` at its acronym
  boundary. Both are now searchable by their components; the original text remains
  searchable for exact identifier evidence. This has dedicated regressions even though
  this last change did not increase the aggregate benchmark hit count.

Migration scope recognizes whole-word migration/migrations, database or SQL schema or
constraints, and schema change/changes. It is derived once from the original task.
Follow-up model terms cannot enable it. A JSON-schema task does not qualify by itself.
Even approved migrations require this scope. Neutral migration evidence remains ineligible
as a reusable production pattern. Forbidden/discouraged/unknown quality and mock, test,
generated or deprecated classification evidence still fail closed.

## Measurement

| Offline variant | Required path occurrences found |
| --- | ---: |
| v2 | 30/36 |
| Short acronyms and explicit migration scope | 32/36 |
| Plus eligible hyphenated path identifiers | 33/36 |
| Final v3 with snake-case/acronym splitting | 33/36 |

Recovered paths are `EnergyPriceCsvParser.java`, `price-import.component.scss`, and
`002-domain-tables.sql`. Three omissions remain after successful candidate admission:
`period-api.util.ts` ranks 56, `004-market-and-weather.sql` ranks 32, and
`AlarmThresholdService.java` ranks 24 for their respective tasks. No file-count increase
or task-specific required-path injection was used to force these into context.

This is exploratory replay on the already inspected suite, not independent holdout
validation or a new quality score. It measures pre-budget first-round selection; live
token counting, subsequent budget trimming and answer quality have not been measured.
All 192 canonical A–D preparations remain exactly equal to their frozen preflight.
No model calls or Solar source edits were made in this iteration.

## Evidence and verification

Local artifacts under `.smc/experiments/solar-phase5-20261008/`:
`live-retrieval-scope-v3.json`, `live-retrieval-identifiers-v3.json`,
`live-retrieval-final-v3.json`, `retrieval-v3-comparison.json`, and
`canonical-preflight-after-retrieval-v3.json`. Trace identity is
`live_hybrid_retrieval_v3`, including explicit `migration_evidence` scope.

Regression coverage includes acronyms, compound path names, SQL identifiers, both lexical
and hybrid SQL preparation, migration quality/safety guards, unchanged pattern approval,
JSON-schema non-admission, model follow-up scope preservation and filtering before
embedding calls. The full quality-check log is `.smc/retrieval-v3-check.log`.
Final checks passed lint, formatting, strict typing and both architecture contracts;
**1,887 tests passed and 15 Windows symlink tests were skipped** in 192.70 seconds.
`git diff --check` also passed.
