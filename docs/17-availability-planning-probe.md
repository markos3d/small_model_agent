# Availability planning probe

This is a diagnostic probe against the user's existing availability task in
`C:/workspace/qwen-worktree`. It is not the canonical Phase 5 benchmark and contains no
human scores or claim that the empirical execution gate has passed.

## What the probes established

1. The first hybrid graph implementation displaced the explicit poll constant and SQL
   implementation with broadly connected files. Degree-weighted graph evidence and two
   preserved explicit identifier matches now keep `Constants.java` and
   `PlantCurrentViewRepository.java` first. A regression test covers ubiquitous imports.
2. Prompt instructions alone did not reliably produce bare JSON. One answer arrived in
   Markdown fences and was correctly retained as an invalid schema response.
3. Adding constrained decoding exposed an incompatibility with the free-prose `\S`
   pattern. A two-request synthetic differential probe returned `I` with the pattern and
   `Inspect the scheduler configuration.` without it, changing only that constraint.
   Free prose now uses length constraints plus local nonblank validation. Trivial prose
   is rejected rather than accepted as a complete plan.
4. The corrected run produced 2,090 completion tokens across two evidence rounds, with
   no repair calls and valid source citations. It included the constant, availability
   repository query and scheduler route builders. It also explicitly reported missing
   evidence. Its session ID is `939429a88429469685ce26c32be1d08c`.

Local captured artifacts are `.smc/reports/availability-runtime-v3.json` through
`availability-runtime-v6.json` and `schema-differential-result.json`. They are ignored by
Git because they include private project evidence. Runtime sessions are separate from
the target's benchmark evidence database. Earlier unsuccessful probes are retained as
historical observations, not silently rewritten into successes.

## What remains unresolved

The corrected model still recommends deriving availability from the scheduler while
acknowledging missing evidence. Some citations are exact but weak support for the breadth
of the associated claim. Matching source text does not prove the intended business
definition of availability, actual scheduler configuration, or the suitability of an
implementation change. The rendered output now marks proposals with gaps as provisional.

Before implementation, distinguish historical data coverage, collector communication
freshness, scheduled acquisition success, and plant operational availability; establish
which metric the product needs. Actual schedules and collector behavior must be checked.
Those judgments were not made by this probe, and no target source or tests were changed.

The remaining empirical work is a curated multi-task suite, comparable runs across all
four baselines, and attributable human evaluation. The new local runtime capabilities
make that investigation inspectable; they do not substitute for it.
