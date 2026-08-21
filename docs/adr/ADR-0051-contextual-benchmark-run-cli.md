# ADR-0051 — Contextual Benchmark Run CLI Ownership

## Status

Accepted for additive local Phase 5 execution ownership of baselines B–D. This decision
does not alter `smc benchmark run`, any existing output, configuration schema version 1,
or exit codes 1–14. It authorizes implementation but not an empirical run in this session.

## Context

The existing `smc benchmark run` command and bootstrap are the closed production owner of
the version 1 `user_prompt_only` lineage. Contextual input preparation, execution,
observation, trace construction, JSON identities, and schema-v4 persistence now exist as
additive contracts, but no production composition selects their distinct local authorities.

Adding a `--baseline` option to the existing command would change its help, accepted input,
failure surface, bootstrap, and output semantics. It would also make optional manifest,
plan, tokenizer, and repository evidence appear on a command whose version 1 meaning is
exactly user-prompt-only. A separate command keeps that interface closed.

The suite orchestration seam permits caller-owned preparation for each task and therefore
does not own repository checkout. The current CLI has one repository-root argument and no
accepted checkout manifest or multi-repository materialization contract. It can safely run
only against the current pinned checkout described by the existing Git adapter. It must not
silently checkout, fetch, or infer another revision.

## Decision

Add `smc benchmark run-contextual` with:

- repository-root argument `path`, defaulting to `.`;
- required `--run-id`;
- required canonical suite path `--suite`;
- required `--baseline`, accepting exactly `agents_md`, `manually_selected_files`, or
  `smc_context_packet`;
- `--manifest`, required only for `manually_selected_files`;
- `--plan` and `--tokenizer`, required only for `smc_context_packet`;
- unchanged `--format human|json` behavior through the existing output writer.

Baseline-specific options supplied to another baseline are invalid configuration. Relative
suite, manifest, plan, and tokenizer paths resolve under the requested repository root but
no resolved path is emitted by the new command.

The production bootstrap loads unchanged configuration schema version 1, requires the
configured benchmark trace database to exist, and describes the current repository through
the existing Git metadata adapter. Every suite task must name the current exact 40-hex
checkout revision; existing B/C/D preparation contracts make a mismatch a closed input
failure before model invocation. The command owns no checkout, fetch, branch, worktree,
repository registry, or multi-repository lifecycle.

Composition is baseline-specific:

- `agents_md` uses the stable bounded nonsymlink root AGENTS.md source and current revision;
- `manually_selected_files` loads one explicit canonical bounded manifest and uses the
  confined stable selected-file reader plus current revision;
- `smc_context_packet` loads one explicit canonical bounded plan, requires the latest
  completed scan for the current repository identity, loads the existing configured
  knowledge and pattern inventories, and composes the unchanged Phase 4 JSON use case with
  the explicit tokenizer artifact.

All baselines reuse the accepted contextual OpenAI-compatible runner, suite coordinator,
trace-set builder, schema-v4 storage coordinator, and immutable runner configuration. A new
thin application coordinator validates the run ID before suite execution, then builds and
stores the complete observation set. No partial observation or trace set is stored.

Success output contains exactly command, `stored` status, baseline, run ID, and task count.
Failure output contains only command, `failed` status, requested baseline and run ID, plus
when available the closed contract identity, outcome, reason, and task ID. Configuration or
precondition failures retain only their existing sanitized code/message discipline. New
output never contains a suite/manifest/plan/tokenizer/database/repository path, revision,
prompt, model output, context, selected file, scan, adapter, host, or exception detail.

The command returns existing success code 0, invalid-configuration code 2, general-failure
code 1, or benchmark-run-failure code 14. No exit code is allocated. The current
`benchmark run` function, help, output fields (including its legacy suite path), bootstrap,
tests, and `user_prompt_only` storage remain unchanged.

## Constraints

- The model identity remains exactly `unsloth/Qwen3.8-27B-NVFP4` at revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`.
- The command performs no retry, fallback, partial persistence, prompt modification,
  baseline substitution, evidence repair, or post-hoc attribution.
- Configuration, registry, credential, scorer, and immutable evidence lifecycle contracts
  remain unchanged.
- This decision adds no human sheet, scoring, aggregation, comparison, report, threshold,
  grade, ranking, significance, Phase 6, Phase 7, or Phase 8 behavior.
- Implementation tests use local fakes/transports only. Real model/network execution and
  empirical evidence remain unauthorized in this working session.

## Consequences

Positive:

- the legacy command stays byte-for-byte and behaviorally closed
- each contextual baseline has explicit required local authority and cannot borrow another
  baseline's optional fields
- current-checkout continuity fails before model work without creating checkout lifecycle
- new terminal output is narrower than the legacy path and preserves sanitization

Negative:

- callers use a second run command for B–D
- SMC runs require an explicit tokenizer artifact in addition to the plan and prior scan
- suites spanning different checkouts or repositories cannot run through this local command
- CLI availability does not establish empirical Phase 5 completion
