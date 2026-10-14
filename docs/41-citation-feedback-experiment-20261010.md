# Citation repair feedback experiment — 2026-10-10

An additional feedback variant was tested and rejected. The production planner retains
the previously checked repair-cap behavior from
[the full live evaluation](40-autonomous-evaluation-20261010.md).

## Hypothesis and bounded implementation

Twelve invalid plans in the 24-task batch could not invoke a repair with the original
full-reserve policy. The retained repair-cap correction enables that generation, but two
of three diagnostic tasks still fail exact citation validation. The next hypothesis was
that index/reason feedback alone did not help the model copy HTML attributes faithfully.

The trial kept strict validation and added at most four unique verified source-line
fragments, each limited to 256 characters, to repair feedback. Only already supplied
lines with quote mismatches could produce hints. Unknown source IDs, unavailable lines,
schema errors and valid answers supplied no copying hints. All original issues remained
present; no answer or citation was rewritten automatically.

The regression showed the old feedback lacked that source fragment. Six added tests
checked hint delivery, unavailable evidence, deduplication and bounds. The candidate
passed full lint, formatting, strict typing, architecture and test checks:
**1,937 passed, 15 Windows skips**, with 80 focused planning/citation tests.

## Actual live result and decision

The same three original prompts were run against the pinned isolated checkout and the
approved internal model, with no-thinking, two evidence rounds and one repair. The
candidate returned **0/3 schema/citation-valid plans**, compared with **1/3** in the
separately retained repair-cap diagnostic. All three used their one repair; output limits
fit the actual window. Citation errors still included removed quote marks or altered
spacing in HTML attributes. The previously valid host repair was also invalid here.

This is a small, exposed exploratory comparison, not a statistical quality estimate.
There is no demonstrated live benefit from retaining the extra feedback complexity.
The candidate source and all requests/results are preserved, and the added helper,
prompt changes and six candidate-only tests were removed from production. The planner's
source digest matches the preceding repair-cap run exactly; the validator matches its
unchanged Git version. The restored 74 focused tests pass and formatting/diff checks pass.
The prior complete **1,931-test** check applies to the retained repair-cap implementation.

Mechanical audit checks exact request and answer bindings, actual per-generation output
limits and token usage. All three sessions round-trip exactly. Canonical sheet hashes and
both Solar source trees remain unchanged. No human score or semantic correctness claim
was produced. Further work should prioritize source-backed answer review and measured
general improvements, preserving strict rejection of incorrect citations.

## Evidence

Bundle: `.smc/experiments/solar-live-citation-feedback-20261010`.
It contains specification, requests, parsed API responses, plan artifacts,
`mechanical-audit.json`, `session-content-audit.json` and the four candidate files under
`candidate-source/`. Candidate checks: `.smc/citation-feedback-check-20261010.log`.
Restored checks: `.smc/feedback-revert-targeted-20261010.log`.
