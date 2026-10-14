# Live planning budget and follow-up validation — 2026-10-10

Actual production CLI validation exposed issues that the earlier prepare-only retrieval
replays could not measure. The final diagnostic returns **three schema/citation-valid
plans**, retaining **16 sources per task** under the real 32,768-token window and
8,192-token output allowance. Five of six required path occurrences are selected after
budgeting and follow-up. The remaining omission is `period-api.util.ts`.

This is technical execution evidence, not verified semantic correctness or human Phase 5
acceptance. The existing implementation scope through Phase 8 remains separate from that gate.

## Reproduced defects and implementation

The initial period task needed 62,196 prompt tokens. Whole-file trimming made 15 tokenization
calls and retained only two files, losing both expected paths. The three initial tasks
retained 2/4/2 files. All three exhausted 8,192 output tokens in thinking mode before
producing a final answer.

The planner now tries bounded excerpt caps of 180, 90, 45, 24 and 12 lines before
dropping sources. It retains up to eight strong matched lines and nearby already-supplied
source lines; path-only excerpts retain initial lines. Text and line numbers remain exact,
and gaps are explicit in model guidance. Scores retain the original retrieval provenance.
Every changed packet is counted by the served tokenizer with its applicable rules.
Instructions and mandatory knowledge are not compacted. `maximum_excerpt_lines` exposes
the applied cap. Whole-file fallback remains available when compact evidence still cannot fit.

Deterministic regressions reproduce whole-file loss with normal and long source lines,
then verify preservation of both files and exact citations. Additional tests verify a
late explicit identifier, original source-line membership, changed excerpt hashes and
path-only initial line numbers.

Live answers requested `P1D`, `ADD` and `NOT`, which the four-character follow-up minimum
rejected despite the initial query supporting short uppercase identifiers. The proposal
schema now accepts the same two/three-character uppercase identifier shape. Ordinary
identifiers still require at least four characters; lowercase short words, one-character
terms, paths and punctuation remain rejected. Citation validation remains unchanged.

Alphabetically taking the first six distinct follow-up terms could exclude every term
from a separate evidence gap. Selection now visits gap lists in rounds, preserves their
order, removes duplicates and retains the same six-term limit. A regression demonstrates
that a second gap's collector source is now retrieved. Original-task migration scope,
hard filtering, two evidence rounds and the global one-repair limit remain intact.

## Preserved live experiments

All variants use the three unchanged frozen-suite prompts for `period-series-budget-dst`,
`price-open-tail-migration` and `threshold-scope-migration`, in that order. They use the
isolated checkout at `6574cd7c7bc06782aca6427982f6bccce65df740` and the already approved
internal endpoint `http://192.168.30.62:8080`, serving `unsloth/Qwen3.8-27B-NVFP4`.

| Diagnostic variant | Thinking | Repair limit | Final selected files | Valid plans |
| --- | --- | ---: | --- | ---: |
| Original whole-file budget selection | enabled | 0 | 2 / 4 / 2 | 0/3 |
| Compact caps through 45 lines | disabled | 0 | 6 / 14 / 6 | 2/3 |
| Compact caps through 12 lines, old follow-up schema | disabled | 0 | 15 / 10 / 16 | 0/3 |
| Same compact caps and old schema, bounded repair | disabled | 1 | 15 / 10 / 16 | 0/3 |
| Final compact caps, aligned schema and gap coverage | disabled | 1 | 16 / 16 / 16 | 3/3 |

Earlier failures are retained rather than replaced. Several settings and code paths
changed across these exploratory diagnostics; this table is not a controlled answer-quality
comparison or independent replication. Disabling thinking is explicit and is not a new
default. The final diagnostic used two evidence rounds per task and **zero repairs** despite
allowing one. Total observed final usage was 143,652 prompt tokens and 9,744 generated tokens.
All three final results still report semantic correctness as unverified.

Each new bundle contains the specification, unchanged prompt-suite digest, request JSON
bytes and hashes, parsed API response objects, timings, CLI output, result artifacts and
outcomes. Parsed response objects are not raw HTTP response bytes. Final bundles also
record relevant SMC source digests. Expected paths are scored only after planning and
never added to model inputs or production retrieval.

## Verification and remaining work

All three final sessions were read back through `smc review`. Every stored artifact field
equals the corresponding CLI result field; only the CLI's additional `session_id` differs.
Checkout commit/configuration remained unchanged, and both Solar working trees had no
tracked source differences. The planning commands modified no Solar source or migrations
and ran no Solar tests. This project's own quality checks are separate.

All **192 canonical A–D preparations remain identical** to the frozen preflight after
the final code changes. The final SMC checks passed lint, formatting, strict typing and
both import contracts, with **1,926 tests passed and 15 Windows symlink-privilege skips**
in 117.41 seconds. `git diff --check` passed.

The [subsequent production budget audit](39-implementation-completion-20261010.md)
checks all 24 tasks and confirms 35/36 required path occurrences survive the actual
first-round budget. It generated no answers and retains a transient failure separately.

The last required-path omission, independent semantic
evaluation, accepted task/manual selections and attributable human scoring remain open.
No human scores were generated. Redis and explicitly deferred roadmap extensions remain
outside the current implementation scope.

## Local artifacts

Bundles under `.smc/experiments/`:

- `solar-live-validation-20261010`
- `solar-live-validation-20261010-compact-no-thinking`
- `solar-live-validation-20261010-compact-final`
- `solar-live-validation-20261010-compact-repair1`
- `solar-live-validation-20261010-final-schema`

Final session audits are `session-review-audit.json` and `session-content-audit.json`
inside the final bundle. Canonical audit:
`.smc/experiments/solar-phase5-20261008/canonical-preflight-after-live-planning-final-20261010.json`.
Full checks: `.smc/live-planning-final-check-20261010.log`.
