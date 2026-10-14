# Live planning retrieval v2 — 2026-10-08

The completed 24-task A–D experiment exposed missing required source paths. Its canonical
D context included 20 of 36 predeclared required path occurrences. Investigation kept that
lineage frozen and replayed the actual `ReadOnlyRepositoryPlanner.plan(prepare_only=True)`
with `HybridPlanningSearch` over the same isolated indexed Solar checkout.

## Reproduced causes and implementation

Three minimal regression tests failed before their fixes:

1. A named stylesheet with no task words in its declarations was absent because lexical
   retrieval searched only content. Eligible path matches now contribute candidates and
   a bounded source excerpt, with exact source line numbers.
2. Repeated generic task words displaced specific `hostname`/`ipv4` evidence. Lexical
   scoring now discounts terms by document frequency within the eligible nonempty corpus.
3. Finding a generic task word in any indexed symbol discarded other task words, even
   when they named an indexed file. Grounding now also considers eligible path tokens.

The term weight is `max(1, round(1000 * log((N + 1) / (df + 0.5))))`, where N is the
number of eligible nonempty files and df counts files matching the term in body or path.
Content occurrences remain capped at five. A path term contributes three occurrences
regardless of repeated path segments. Explicit underscore terms retain their factor 20.
The hybrid component weights, two identifier-anchor limit, hard filters, optional service
configuration and 16-file selection cap are unchanged. Identifier anchors use body score
to preserve their priority independently of filename boosts. Line normalization is performed
once per source line rather than once per query term; this preserves matching semantics.

Trace identity is `live_hybrid_retrieval_v2`. Evidence exposes `path_matched_terms` and
`path_score`; merged follow-up evidence retains path provenance. The default hybrid and
explicit lexical planning modes both consume the corrected lexical evidence function.
No expected paths, task IDs or Solar-specific names are used by production retrieval.

## Offline results

| Replay | Required path occurrences found | Selected files across 24 tasks |
| --- | ---: | ---: |
| Existing live hybrid | 25/36 | 384 |
| Path evidence only | 28/36 | 384 |
| Path evidence plus document frequency | 30/36 | 384 |
| Final v2, including path grounding | 30/36 | 384 |

Five previously missing required files are recovered: host validator, price-import
component, revenue-chart utility, threshold metric and weather resource. No previously
found required path occurrence was lost. This is exploratory evaluation on the existing
suite, not an unseen holdout or proof of answer quality. All runs are prepare-only:
server token-budget fit, later budget trimming and model answers were not measured.
The 384 live selections and canonical D's 219 selections have different policies and
limits; the 25→30 comparison is the direct before/after comparison.

Four eligible required files remain outside the first 16: period API utility (rank 60),
energy-price CSV parser (17), price-import stylesheet (29), and alarm-threshold service
for the scope migration task (23). Two required SQL migrations remain excluded because
their indexed quality is `neutral`, which the live production-pattern policy does not
admit. The fix does not broaden that policy or claim all 36 paths are retrievable.

Local diagnostic artifacts live under `.smc/experiments/solar-phase5-20261008/`:
`live-retrieval-before.json`, `live-retrieval-path-v2.json`,
`live-retrieval-specificity-v2.json`, `live-retrieval-final-v2.json` and
`retrieval-v2-comparison.json`. The diagnostic replay driver is clearly marked in
`.smc/replay_retrieval_20261008.py`; it scores ground truth only after production retrieval.

## Validation

Targeted tests cover path-only evidence, empty files, exact token boundaries, bounded
line-numbered excerpts, repeated segments, deterministic ordering, follow-up provenance,
specific terms versus boilerplate, hard filters before reranking, identifier-anchor
priority, and the governed prepare-only planner. All 41 targeted tests pass.
Final `uv run --no-sync python scripts/check.py`: lint, format, strict typing and both
architecture contracts pass; **1,866 tests passed, 15 Windows symlink tests skipped**
in 135.38 seconds of pytest time. `git diff --check` passes.
Re-running production A–D preflight proves all **192 canonical preparations remain exactly
equal** to the frozen preflight. No new model calls or source edits to Solar were made.
