# Autonomous planning quality work — 2026-10-12

The user authorized continuing until the runtime is suitable for their controlled testing.
This is a readiness judgment for read-only investigations and reviewed proposals. It does
not grant semantic correctness to model text or close attributable human Phase 5 acceptance.

## Changes

Production planning now passes exactly the selected numbered source lines to the model
adapter through an optional grounded-generation capability. The server's citation schema
enumerates source ID, line and quote together. Quotes are actual trimmed source substrings,
bounded to 4,000 characters. Blank lines cannot supply findings. Other structured-answer
callers retain their existing API. Strict local JSON/citation validation remains unchanged.

The served internal model supports this object-enum schema: three formerly citation-invalid
diagnostics passed immediately. The mechanism uses JSON-schema constrained generation;
[XGrammar's documentation](https://xgrammar.mlc.ai/docs/latest/start/quick_start.html) explains
the general decoding mechanism, while the captured internal requests establish compatibility
with the actual served endpoint.

Grounded generation also has two schema branches. An answer with missing evidence must have
an empty `implementation_steps` array. Guidance requires investigation before changes,
preserves historical data pending an evidenced resolution policy, and distinguishes client
cancellation from admitted server writes. Imports/signatures and requested improvements
are explicitly insufficient evidence of implementation behavior or defects.

The planner adds `implementation_status`:

| Value | Meaning |
| --- | --- |
| `blocked_missing_evidence` | Valid model answer still has unresolved gaps. |
| `unverified_proposal` | Model reports no gaps; semantic correctness remains unverified. |
| `unavailable` | No valid complete model proposal is available. |

For blocked answers, the rendered `answer` shows the first investigation description,
findings, hypotheses and missing evidence. It withholds the raw recommendation,
implementation steps and regression instructions. The original `raw_answer`, `proposal`
and all rounds remain available for review. JSON clients must respect the status; raw
proposal fields are not approved instructions. A no-gap result is not automatic approval.

Follow-up terms now accept bounded CSS identifiers such as `focus-visible`, `sample-link`
and `--sys-primary`. Paths and command-like strings remain invalid. This recovers the
actual global reset focus rule in the price-import diagnostic without inserting expected
Solar paths. Original source eligibility and migration scope remain enforced.

## Measurements

| Run | Tasks | Exact schema/citation-valid final plans |
| --- | ---: | ---: |
| Citation-bound generation, original 32k lexical profile | 24 | 24 |
| Evidence-gated generation, 32k syntax profile | 24 | 24 |
| Evidence-gated 64k lexical diagnostic | 6 | 6 |
| Evidence-gated 64k syntax diagnostic | 6 | 6 |
| Final checked 64k lexical batch | 24 attempted | 23; one server-unavailable failure |
| Separately retained retry of the failed task | 1 | 1 |

The earlier retained 13/24 standard batch remains unchanged historical evidence. The
citation-only run needed zero repairs, but content review found premature changes including
destructive older-open-tail cleanup and an incorrect RxJS cancellation recommendation.
Correct citations therefore do not establish semantic correctness.

All 84 selected final raw answers were read (the earlier 60 plus 24 successful final-profile
records). Separate `semantic-review.json` files bind notes
to exact plan/text hashes and verified pinned Solar sources. The evidence gate withholds
changes while gaps remain; raw hypotheses still have errors, including transaction
serialization, scope incarnation, null/zero and missing-method inference. No numerical
semantic pass threshold or human scores were invented.

## Recommended project profile

The endpoint reports a 262,144-token server window. The 32k caller ceiling frequently forced
16 files down to 12 lines each. Six 64k diagnostics retained larger implementation bodies:
the existing forecast guard and failure-state clearing, the immediate file-signal clear
versus selection-time native-picker reset, and materialization/write ordering are visible.

Use the **64k lexical profile** for the configured internal server. Both 64k variants pass
citations, but parser results remain mixed: one syntax output incorrectly requires forecast
offset 0, while the source rejects only positive offsets. Parser selection remains opt-in;
the framework's 32k default remains compatible with other configurations.

```powershell
uv run --no-sync smc plan "Investigate the existing generation forecast resolution contract" --project C:/workspace/small_model_agent/.smc/workspaces/solar-phase5-20261008 --maximum-tokens 65536 --maximum-output 8192 --evidence-rounds 2 --repair-attempts 1 --no-thinking --output C:/workspace/small_model_agent/.smc/forecast-user-test.json --format json
```

The first full run is retained in `.smc/experiments/solar-live-quality-64k-final-20261012`:
23 tasks passed and `threshold-write-failure-state` failed with `server_unavailable`, leaving
no final plan. Its successful retry is separate in `solar-live-quality-64k-retry-20261012`.
The explicitly attributed `solar-live-quality-64k-verified-20261012` consolidation copies
23 original records and one retry; it does not rewrite or hide the first failure.

The selected 24 records have **24 valid plans, zero repairs and 48 generation requests**.
All 24 report missing evidence and have `blocked_missing_evidence` status. Twenty-three
retain uncompacted excerpts; one uses the 180-line ceiling. Required path coverage is
**32/36**, so the larger window does not establish complete retrieval. No plan is approved
for automatic implementation.

The final content review records substantial improvement in availability SQL, forecast
guards, file-retry behavior and revenue null handling. It also records critical remaining
errors: 95/97 rather than 92/100 DST quarter-hour slots, confusing partial-index exclusion
with a row-shape constraint, and treating read cancellation as server-write cancellation.
Some wrong statements remain in displayed hypotheses or missing-evidence descriptions.
The gate withholds implementation instructions; it cannot prove arbitrary natural-language
claims. The 24 source-bound reviews document these limits without inventing human scores.

The readiness decision is **controlled read-only user testing**, with review of cited
source and recorded corrections before acting on any proposal. Semantic and human
acceptance remain open. The new [testing guide](49-quality-user-testing-20261012.md) and
`.smc/user-testing-quality-20261012.zip` package provide the handoff. The earlier ZIP is
unchanged historical evidence.

## Verification

The code passes all gates: lint, format, strict typing, both architecture contracts and
**1,955 tests**, with **15 Windows skips**. All **192 canonical preparations remain unchanged**.
Final log: `.smc/evidence-gate-check-verified-20261012.log`.

The initial style failures and incorrect direct pytest invocation are preserved. The repo's
standard Python module invocation resolved collection errors without changing test behavior.
After measurements, only stdlib import ordering and an adjacent string-literal line break
changed; the recorded AST comparison proves identical non-import statements and import set.

All completed run sessions round-trip exactly; request hashes, actual output budgets,
source-bound citation choices and empty implementation arrays with gaps are audited.
Solar source/configuration and the original testing ZIP/human sheets remain unchanged.
No code was applied to Solar, committed, pushed or published.
