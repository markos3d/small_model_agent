# Live planning retrieval v5 — 2026-10-09

The follow-up to [v4](35-live-retrieval-v4.md) recovers application evidence for queries
written using database column names. The same 24-task offline replay improves from
**33/36 to 34/36 required path occurrences**, with no lost required paths and the
unchanged 16-file limit (384 selections).

## Reproduction and change

A query for `plant_id` and `device_id` previously found SQL columns but missed Java
usages such as `getPlantId()` and `getDeviceId()`. Source identifiers were split into
components, but query identifiers were not. A deterministic regression reproduced an
empty result for that application source before the fix.

Matching now accepts both the original query term and its normalized identifier
components, using the existing source normalization. Components must be contiguous
and bounded: `plantIds()`, `implantId()`, `plant.getId()` and unrelated separated
words do not match `plant_id`. This applies to source lines and file paths. Equivalent
spellings count once per line, retain the original query term in evidence, and use
the existing identifier weight and document-frequency calculation.

New tests cover source matching, boundary exclusions, equivalent-spelling score parity,
path-only matching, and full prepare-only planning through lexical and hybrid search.
Trace identity is `live_hybrid_retrieval_v5`.

## Measurement and limits

`AlarmThresholdService.java` moves from rank 24 to rank 4 for `threshold-scope-migration`.
`period-api.util.ts` and `004-market-and-weather.sql` remain outside the selection
limit at ranks 56 and 32 for their respective tasks. No expected-path data enters production search.

This is exploratory replay on the inspected suite, not holdout validation or an answer
quality measurement. Token-budget trimming and model output were not evaluated.
All 192 canonical A–D preparations remain exactly equal to the frozen preflight.
No model calls or Solar source edits were made.

Local artifacts under `.smc/experiments/solar-phase5-20261008/`:
`live-retrieval-identifiers-v5.json`, `retrieval-v5-comparison.json`, and
`canonical-preflight-after-retrieval-v5.json`. The full quality-check log is
`.smc/retrieval-v5-check.log`.

Lint, formatting, strict typing and both import contracts passed. The complete suite
finished with **1,895 passed and 15 Windows symlink-privilege skips** in 216.32 seconds.
`git diff --check` passed.
