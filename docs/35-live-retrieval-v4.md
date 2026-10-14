# Live planning retrieval v4 — 2026-10-09

The graph-ranking follow-up to [v3](34-live-retrieval-v3.md) fixes two reproduced
correctness defects. Offline selection remains **33/36 required path occurrences**
on the same 24 tasks, with 16 files per task (384 selections) and no lost required paths.
This change does not recover the three remaining omissions.

## Reproduction and implementation

Previously, the last indexed relationship between two files overwrote earlier confidence.
Reversing a strong import and a weak reverse-direction feature relationship changed
candidate order. Multiple symbol relationships could also collapse into a same-file edge,
increasing the degree used to discount real neighbors. Zero-confidence edges admitted
otherwise unmatched files and diluted the scores of supported neighbors.

File-pair confidence now takes the maximum across relationships and directions. Duplicate
relationships do not accumulate extra support. Same-file and zero-confidence edges are
excluded before degree calculation and candidate admission. The two lexical graph anchors
retain ranked order rather than being iterated as a set. Hard filtering still precedes
graph construction. Trace identity is `live_hybrid_retrieval_v4`.

Two regression tests failed against v3, then passed with the implementation. They verify
identical evidence and traces under reversed relationship order, strongest-confidence
aggregation, and exclusion of same-file and zero-confidence graph contributions.

## Measurement and limits

The ordered selection changes for 12 of 24 tasks; required-path coverage is unchanged.
The missing files still rank 56 (`period-api.util.ts`), 32 (`004-market-and-weather.sql`)
and 24 (`AlarmThresholdService.java`) for their respective tasks. The reproduced graph
defects therefore do not explain those omissions. No task-specific paths, expected-answer
data or larger file limits were introduced into production retrieval.

Replay is exploratory prepare-only evidence on the inspected suite, without token-budget
trimming, generation or human scoring. It establishes neither answer-quality improvement
nor independent holdout performance. All 192 canonical A–D preparations remain exactly
equal to the frozen preflight. No model calls or Solar source edits were made.

Local artifacts under `.smc/experiments/solar-phase5-20261008/`:
`live-retrieval-graph-v4.json`, `retrieval-v4-comparison.json`, and
`canonical-preflight-after-retrieval-v4.json`.

The full quality-check log is `.smc/retrieval-v4-check.log`.
Lint, formatting, strict typing and both import contracts passed. The complete suite
finished with **1,889 passed and 15 Windows symlink-privilege skips** in 159.80 seconds.
`git diff --check` passed.
