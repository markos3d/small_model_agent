# Source excerpt experiments — 2026-10-12

This slice adds an explicit experimental parser-backed excerpt option. Lexical compaction
remains the default because the measured outputs still contain semantic mistakes. Neither
trial changes Solar sources, human scores or earlier bundles.

## Rejected contiguous-window candidate

The first candidate selected contiguous passages and reduced import/comment influence.
Two independent Java/TypeScript fixtures retained their guard/error bodies; 61 focused tests
passed. Reconstructed availability SQL coverage improved from 0 to 10 target lines, while
three other target bodies remained missing. The separate live trial produced **0/3 valid
plans**, compared with **1/3** in the retained baseline for acknowledgement, availability
and import retry. It was reverted. Source and fixture snapshots remain under
`.smc/experiments/excerpt-window-20261012/`; all outputs remain in
`.smc/experiments/solar-live-excerpt-window-20261012/`. Candidate-specific fixtures were
archived rather than left as failing tests for a rejected implementation.

## Parser-backed option

`TreeSitterPlanningRegions` extracts transient Java/TypeScript method, named-function and
event-pipeline line boundaries from the exact fingerprint-verified source text. Unknown
languages and malformed syntax use lexical fallback. No database or canonical schema changes
are needed. An application port keeps parsing in the adapter layer.

Only selected eligible files are parsed. Compaction retains relevant short bodies and bounds
larger ones from the available body start. Every returned line belongs to the already retrieved
evidence. Smaller budgets are recomputed from the uncompressed selected evidence to preserve
alternative region choices. Actual tokenizer bounds and strict quote validation remain.

Explicitly opt in through the target project's `.smc/config.yaml`, preserving other sections:

```yaml
planning:
  excerpt_selection: syntax
```

`excerpt_selection: lexical` remains the default, independently of `planning.retrieval`.
The isolated Solar configuration was not changed. A bootstrap audit verifies that default
planning never constructs the syntax provider, syntax preparation succeeds, and uncompressed
prepare messages remain identical.

Tests cover a complete TypeScript failure pipeline, Java body boundaries after Unicode,
invalid/unknown-language fallback, real planner budgeting, forbidden-source exclusion and
configuration validation. Reconstructed 12-line diagnostics recover 8 acknowledgement lines,
all 4 forecast-guard lines and all 6 import-submit lines. SQL body coverage and the absent
global stylesheet are outside these method-boundary results.

## Live measurement and decision

| Diagnostic task | Retained baseline | Parser trial |
| --- | --- | --- |
| Active alarm acknowledgement | citation-invalid | valid |
| Forecast resolution | citation-invalid | valid |
| Price import retry | citation-invalid | citation-invalid |
| Availability | valid | citation-invalid |

The parser trial yields **2/4 valid plans**, against **1/4** in the older retained run.
Both are exposed observations on inspected tasks, not independent or causal quality evidence.
Calls use the approved internal model, 32,768 total tokens, 8,192 output ceiling, two evidence
rounds, one repair and no thinking. This trial directly composed the provider before the opt-in
switch existed; the switch now composes that same provider only when explicitly requested.

Content inspection limits the claim: acknowledgement recognizes the existing failure event
but still recommends replacing failed-load null with an empty list; forecast follows frontend
policy but loses backend service evidence after follow-up; import retry distinguishes immediate
local clearing from native picker reset but lacks success/replacement ownership; availability
misstates silent collectors and polling duplicates. The option is therefore experimental and
disabled by default. No aggregate semantic acceptance score is inferred from citation validity.

Request/answer/budget audits and seven exact session exports are preserved in the two trial
bundles. The earlier review reports and testing ZIP remain unchanged snapshots. All 192 canonical
preparations remain identical. The directly enabled candidate passed 1,935 tests and 15 Windows
skips; the preceding format-only failure is retained. Final opt-in checks are recorded separately
in `.smc/syntax-region-opt-in-check-20261012.log`.

The final opt-in implementation passes all checks: lint, formatting, strict typing, both
architecture contracts and **1,938 tests**, with **15 Windows skips**. Mechanical audits
verify all trial request hashes, actual output budgets and retained answers; session exports
match all seven plans exactly. No background experiment remains running.

The next quality experiment should preserve relevant cross-layer evidence during follow-up
while selecting body-aware excerpts, using fresh tasks and explicit semantic checks. This slice
does not automatically enable the experiment, apply Solar edits, commit or push.
