# Solar expansion — 24 code-backed task candidates

This is an assistant-prepared expansion after the [technical pilot](../../22-solar-technical-pilot-results.md),
not an accepted human-curated benchmark. It contains 21 new candidates and the three
pilot tasks, explicitly marked `pilot_exposed` in `candidates.json`. Proposed changes are
work candidates, not assertions that production defects exist or business owners want them.

The target remains `6574cd7c7bc06782aca6427982f6bccce65df740`. All 60 distinct selected or
required paths were checked against Git and read locally. Each candidate records source
SHA-256 values, exact symbol-anchor lines, a code-confirmed observation and a separate
business/quality assumption. These are assistant checks, not human rubric scores.

| Category | Candidates |
| --- | --- |
| Angular component modification | revenue-chart-null-gaps; price-import-retry-file |
| Angular form | price-entry-range-validation; device-host-validation-boundaries |
| NgRx change | threshold-write-failure-state; energy-price-company-switch; active-alarm-ack-failure |
| SCSS change | price-import-keyboard-focus; thresholds-responsive-focus |
| Spring endpoint | weather-backfill-endpoint-validation; threshold-endpoint-scope |
| Service modification | threshold-inheritance-audit; power-curve-live-tail; price-open-tail-correction |
| Repository query | availability-window-audit; forecast-calibration-sparse-slots; revenue-query-company-scope |
| PostgreSQL migration | threshold-scope-migration; price-open-tail-migration |
| Cross-stack feature | forecast-resolution-contract; period-series-budget-dst |
| Bug investigation | price-csv-dst-offsets; report-series-alignment |
| Refactoring plan | report-mapping-refactor |

## Documents and boundaries

- `suite.draft.json`: complete prompts and candidate required paths, all eleven categories.
- `manual.draft.json`: independently enumerated ordered assistant C selections, including
  supporting files and, for the refactoring task, existing tests. Selection quality is
  not established by its overlap with required paths.
- `smc-plan.draft.json`: explicit investigation intent, observed Angular/Spring versions,
  ten candidates and constant 131,072/32,768 budgets. Investigation intent is deliberate
  even for change categories: all prompts ask for a plan and no source application.
- `candidates.json`: reviewer-only evidence and assumptions. **Never send this document
  or expected evidence as model context.**

All three draft schemas validate through `scripts/canonicalize_benchmark.py`. Their
canonical local copies and offline results are in
`.smc/experiments/solar-expansion-preflight-20260908/`. Preflight passed all **192 checks**
(24 tasks × four baselines × two repetitions), `ready=true`, `stable=true`; the largest
D legacy context estimate was 51,310 tokens. Suite SHA-256:
`62309977cba4e7788e3fdadf62ee595008966eea34ddb2281a9cd840a58d30a4`.
No model calls were made for this expansion. Server chat fit and secret review for these
new inputs still precede transmission; offline readiness does not perform either check.

Empty forbidden-path lists deliberately mean **unassessed**, not complete mock-leakage
coverage. Required knowledge/pattern lists are also unassessed. Before quality claims,
curate those lists against actual instructions and inventories. Minimal required-path
precision penalizes useful supporting files and is not an irrelevant-context score.

## What the pilot changed in this preparation

The broader set varies task type, stack, scope and evidence distance. Some prompts name
symbols; others describe behavior in ordinary language. Track these strata separately:
symbol naming can improve lexical retrieval and must not be silently tuned after results.
The selection includes service/DTO/view bindings where needed because the pilot showed
missing call-chain evidence. Two migration candidates ask for additive migrations and
legacy-data audit; they do not request edits to already-applied baseline SQL.

For the next technical experiment, fix the timeout consistently across A–D before the
first generation; the two 360-second pilot diagnostics completed, while 180 seconds
cut off otherwise completing answers. Preserve the canonical B/D inputs for a direct
comparison. Any added tool-free instruction, changed retrieval, deduplication or context
compression belongs to a named variant with its own frozen requests and run IDs.
Keep live-planner evaluation separate from canonical D.

An operator/assistant can perform canonicalization, source review, preflight, execution,
exports and mechanical analysis without waiting for human curation. Human help is needed
for business relevance, whether a proposed change is wanted, answer correctness where
domain knowledge is required, rubric scores and measured correction time. A held-out
subset must be selected before its answers are seen; the three existing pilot tasks
cannot be described as previously unseen evaluation data.
