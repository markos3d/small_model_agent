# Autonomous evaluation continuation — 2026-10-10

The user authorized continuing evaluations and selecting project recommendations before
their later testing. An active Goal continues this work across individual fixes. AI
judgments stay separate from attributable human scoring and do not close the human
Phase 5 acceptance gate.

## Full production live batch

The unchanged 24-task expansion was run through the production CLI in the isolated Solar
checkout at `6574cd7c7bc06782aca6427982f6bccce65df740`. All tasks used the already approved
internal model, explicit no-thinking, a 32,768-token window, an 8,192-token output ceiling,
two evidence rounds and one opt-in repair. Production code stayed fixed for the batch.

All 24 attempts produced retained plan artifacts and durable sessions. **11 plans passed
schema/citation validation; 13 remained incomplete with invalid citations.** All 24 session
artifacts round-trip exactly through `smc review`. Request and prompt hashes and invoked
generation budgets passed audit. Both Solar source trees and configuration are unchanged;
canonical scoring-sheet digests still match the prepared evaluation binding.

Final context covers **35/36 required path occurrences**. The period API utility remains
absent. Observed usage is **1,000,743 prompt tokens and 72,637 generated tokens**, including
follow-up and repair generations. Structural validity is not semantic correctness, and
these inspected tasks are not an independent holdout.

The three previously validated diagnostic tasks have byte-identical first requests and
first answers in this batch, with the same reported fingerprint. They are repeated
observations, not independent quality samples.

## Confirmed repair-budget limitation and correction

Twelve invalid plans had their repair blocked because the implementation required the
entire configured 8,192-token output reserve after appending the rejected answer and
feedback. Their counted repair prompts still left positive output capacity. The thirteenth
invalid plan used its one repair and remained invalid.

Repairs now cap output at the smaller of the configured ceiling and the remaining actual
window, respecting both caller and server limits. No repair runs when capacity is zero.
Each attempt, round and final result records `generation_output_limit`; `maximum_output`
remains the configured ceiling. Truncated or citation-invalid repairs remain incomplete,
and the global one-repair limit remains unchanged. Validation is not relaxed.

The regression reproduced the old failure against caller and server limits. Tests also
cover zero remaining output and truncated repairs, including a one-token remaining window,
without an additional generation or evidence expansion. Full checks pass lint, formatting,
strict typing, both architecture contracts and **1,931 tests**, with **15 Windows skips**.
All **192 canonical preparations** still match frozen preflight; `git diff --check` passes.

The separate three-task live diagnostic and its final results are retained under
`solar-live-repair-cap-20261010`. It measures the budget change independently of any later
prompt/feedback improvements. Enabling a repair is not a guarantee that the model will
correct its citations.

The diagnostic completed **1/3 valid plans**: host validation is now valid; active
acknowledgement and energy-price company-switch plans remain citation-invalid. All three
used the bounded repair. Its output-cap correction is effective, but sufficient repair
capacity alone does not solve source-copying mistakes. These failures remain retained.

## AI quality review in progress

[The protocol](benchmarks/solar-evaluation-20261010/protocol.md) binds evaluation to actual
source and unchanged answers, with explicit prior exposure and five descriptive criteria.
As verified on 2026-10-12, twenty-two task reviews are recorded: active acknowledgement failure,
host validation, responsive threshold focus, price-import keyboard focus, weather backfill,
power-curve live tail, revenue query scope, CSV retry, threshold inheritance, price-entry
validation, open-tail correction, open-tail migration, sparse-slot calibration, forecast
resolution, energy-price company switching, revenue chart gaps, report mapping refactor and
report series alignment, threshold endpoint scope, threshold scope migration and threshold
write failure state and communication availability. They cover 88 original attempt coordinates:
77 retained answers and eleven missing answers, represented by 85 grouped cases. Missing
quality scores remain null. These partial reviews are not a completed overall comparison.
`solar-ai-evaluation-20261010/progress-audit-20261012-availability-corrected.json` verifies every recorded source
digest, answer binding, criterion rationale and unchanged canonical sheet/protocol binding.

Initial findings include progress announcements delivered as final answers, guessed
React/Python paths in the Angular/Spring project, and useful source-backed plans that still
need event-consumer or rendering verification. The keyboard-focus review also found an
existing global focus-visible rule, which must be checked before recommending duplicate
local styles. The newer reviews also distinguish plant coverage from point counts, preserve
the documented UTC calibration key, reject migration remediation that violates the existing
15-minute price-row constraint, and locate unguarded late energy-price completions. See the
[source-grounded findings](42-full-repair-cap-evaluation-20261010.md). Review of the remaining
canonical and live answers continues automatically.

The [bounded source-fragment feedback trial](41-citation-feedback-experiment-20261010.md)
did not improve the three-task live result and was reverted, with the rejected candidate
and failures preserved separately. Production retains the tested repair-cap correction.

Priority next steps are evaluation of the remaining canonical and live answers and a
consolidated set of bounded project
recommendations. Solar
benchmark tasks remain proposed plans; this evaluation does not apply those edits to Solar.

The [complete canonical AI review](43-canonical-ai-review-20261012.md) now validates all
24 tasks: 85 retained answers and 11 missing outcomes across 96 attempts. The remaining
semantic work concerns the 24 latest production live plans, followed by consolidated
recommendations and the user testing package. Human sheets remain unchanged.

The [full retained-version measurement](42-full-repair-cap-evaluation-20261010.md) is now
complete: 13/24 structurally valid plans, unchanged 35/36 required-path coverage and exact
round trips for all 24 sessions. The remaining work is semantic review and the consolidated
recommendations/testing package; the Goal remains active.

## Local artifacts

The continuation is now documented by the [complete canonical AI report](43-canonical-ai-review-20261012.md),
[complete live semantic report](44-live-semantic-review-20261012.md) and
[user testing package](45-user-testing-package-20261012.md). Earlier partial review counts
and Goal-continuation statements above remain progress history. All 24 canonical and 24 live
tasks are reviewed; the human acceptance gate remains open.

- `.smc/experiments/solar-live-expansion-20261010`: specification, requests, parsed API
  response objects (not raw HTTP bytes), results, mechanical/session audits and repeated
  request observations.
- `.smc/experiments/solar-live-repair-cap-20261010`: separate budget-correction diagnostic.
- `.smc/experiments/solar-ai-evaluation-20261010`: bound canonical answer packet and separate
  task reviews; canonical human sheets remain unchanged.
- `.smc/repair-cap-check-20261010.log`: complete project checks.
- `.smc/experiments/solar-phase5-20261008/canonical-preflight-after-repair-cap-20261010.json`:
  unchanged 192 canonical checks.
