# Live planning retrieval v6 — 2026-10-09

The follow-up to [v5](36-live-retrieval-v5.md) improves the same 24-task offline replay
from **34/36 to 35/36 required path occurrences**. No previously found required path
is lost. The limit remains 16 files per task, with 384 selections total.

## Implemented changes

An explicit migration task could select only application services while omitting table
definitions needed to inspect existing constraints. Hybrid retrieval now protects up
to two lexically matching migration files containing visible table-definition hints,
after the existing two explicit identifier anchors. Candidates still pass the original
task's fixed migration scope, quality policy and content deduplication. Their order is
lexical score then path, and protection survives optional reranking.

Table-definition recognition is a lexical hint rather than a SQL parser or validation.
It ignores line comments, nested block comments, quoted identifiers, string literals
and dollar-quoted bodies. Dynamic SQL is not interpreted. Unrelated definitions without
query matches receive no protection. Candidate traces expose
`migration_definition_anchor`; trace identity is `live_hybrid_retrieval_v6`.

Initial query grounding discarded descriptive words that occur beside relevant source
symbols, such as `inclusive` and `dense`. Original query words now survive when they
occur on the same eligible source line as an initially grounded term. Generic planning
and grammatical terms do not anchor this extension. It runs once, without recursive
expansion or adding words absent from the task. Existing unrelated-language-noise
regressions still pass, and excluded sources cannot contribute contextual terms.

Whitespace-only files could previously supply path evidence and alter other files'
document-frequency scores. They now supply neither evidence nor corpus statistics.
This has a deterministic regression alongside the migration and query-grounding tests.

## Experiments and result

| Offline variant | Required path occurrences found |
| --- | ---: |
| v5 | 34/36 |
| Length-normalized saturated frequency | 31/36 |
| Rescaled length-normalized frequency | 32/36 |
| Original scoring plus migration-definition coverage | 35/36 |
| Final: plus contextual query grounding | 35/36 |

The two length-normalization variants were rejected because they lost previously
retrieved required paths. Their scoring implementation and prototype regression are
absent from final source code. Their diagnostic artifacts remain separately named.
The existing capped term frequency, identifier weights and path/body score scales remain.

`004-market-and-weather.sql` is recovered for `price-open-tail-migration`, ranking first
in the final variant. The remaining `period-api.util.ts` omission improves from rank 56
to 44 for `period-series-budget-dst`, still outside selection. Contextual grounding changes
ordered selection for all 24 tasks, so unchanged required-path coverage does not establish
that every newly selected file is relevant. No task-specific expected-path data enters
production retrieval.

This remains exploratory prepare-only replay on the inspected suite. It measures neither
holdout performance, token-budget trimming nor answer quality. All 192 canonical A–D
preparations remain exactly equal to frozen preflight. No model calls or Solar source
edits were made during this iteration. Human acceptance of the empirical Phase 5 gate
remains outstanding.

## Local evidence

Artifacts under `.smc/experiments/solar-phase5-20261008/`:
`live-retrieval-length-v6.json`, `live-retrieval-balanced-v6.json`,
`live-retrieval-schema-v6.json`, `live-retrieval-context-v6.json`,
`retrieval-v6-comparison.json`, and `canonical-preflight-after-retrieval-v6.json`.
The final quality-check log is `.smc/retrieval-v6-check-final.log`.

Lint, formatting, strict typing and both import contracts passed. The full suite
finished with **1,911 passed and 15 Windows symlink-privilege skips** in 149.35 seconds.
`git diff --check` passed.
