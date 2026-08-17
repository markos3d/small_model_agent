# ADR-0027 — User-Prompt-Only Suite Execution Orchestration

## Status

Accepted for the Phase 5 version 1 application-level orchestration that
executes one complete benchmark suite under the `user_prompt_only` baseline
only. Run-ID generation policy, YAML and CLI configuration, authentication,
timestamps, lifecycle, retention, report, and CLI behavior remain unresolved.

## Context

Every seam the orchestration needs is implemented and closed. The
deterministic task, baseline-input, and run-specification preparers build one
canonical invocation description per task and pass every upstream failure
through unchanged by identity. The executor invokes the unchanged runner port
exactly once per successful specification and owns the closed invocation
failure vocabulary. The production adapter accepted in ADR-0026 captures the
four runtime-observation evidence unions in one adapter-owned
single-invocation slot, overwritten by every `invoke` and taken exactly once
by `take_invocation_evidence()`, which fails closed on an empty slot; the
adapter is not safe for concurrent invocation, and ADR-0026 explicitly
assigns the sequential invoke-then-take discipline to this slice. The
attempt-set and observation-set contracts require exactly one
boundary-crossing attempt and one observation per suite task. ADR-0019 fixes
that one explicitly supplied `run_id` identifies one complete suite
execution, that a partial collection is not a version 1 trace set, and that
run-ID generation stays outside the trace contracts. The build-and-store
coordinator binds a supplied run ID to a completed observation set and owns
storage closure.

What is missing is the one application service that drives a complete suite
through those seams: today only an acceptance test performs the chain by
hand, task by task. Three joints are undecided: how the per-task chain and
the evidence slot compose over a whole suite, where the explicit `run_id`
enters, and what closed evidence a task whose chain cannot produce a
boundary-crossing attempt leaves behind.

Alternatives considered and rejected:

- **Wrapping upstream failures in new suite-level evidence** is rejected.
  Task-preparation, baseline-input, run-specification, and suite-decoding
  failures are already closed, sanitized evidence preserving their complete
  source chains, and pass-through by identity is the accepted discipline at
  every existing seam; a wrapper would duplicate their vocabulary and hide
  their identities.
- **Continuing after a broken task chain** — executing the remaining tasks
  and reporting a partial or skipping collection — is rejected. ADR-0019
  fixes that a partial collection is not a version 1 trace set, so every
  invocation after the break would produce evidence that can never be
  stored; stopping at the break is the fail-closed and cheapest behavior.
- **Widening the runner port or response** to carry the observation evidence
  is rejected by ADR-0026 and not reopened.
- **Declaring `take_invocation_evidence` on the existing runner port** is
  rejected. The executor's seam stays exactly as accepted; the orchestration
  instead names the joint capability it needs as its own application port,
  which the ADR-0026 adapter already satisfies structurally without change.
- **Parallel or interleaved task execution** is rejected. The ADR-0026
  evidence slot is single-invocation and sequential by design.
- **Generating the run ID inside the orchestration** is rejected. ADR-0019
  keeps run-ID generation and coordination outside; the ID remains explicit
  caller-supplied evidence.
- **Validating the run ID only after execution**, at trace construction, is
  rejected. A complete suite execution is expensive model work, and the
  closed `invalid_run_id` evidence is identical either way; refusing a run ID
  the version 1 trace contract would refuse before any invocation reuses the
  exact accepted evidence at an earlier, cheaper moment and reopens nothing.

## Decision

The orchestration is one application coordinator,
`UserPromptOnlySuiteExecutionCoordinator` in
`smc.application.execute_user_prompt_only_suite`. It is constructed from
exactly two collaborators: one evidence-taking runner and the existing
`UserPromptOnlyTraceSetBuildAndStoreCoordinator`. It constructs its own
`UserPromptOnlyRunExecutor` around that same runner object and owns the three
deterministic preparers internally, so the invoke-then-take discipline always
runs against one adapter instance. Its single operation accepts exactly one
explicit `run_id`, one successful `BenchmarkSuiteJsonLoadSuccess`, and one
explicitly supplied `UserPromptOnlyExecutableRunnerConfiguration`, and reads
no configuration file, environment variable, or CLI value.

The evidence channel is fixed as one new application port beside the
unchanged runner port: `UserPromptOnlyEvidenceTakingRunnerPort` extends
`UserPromptOnlyRunnerPort` with `take_invocation_evidence()`, whose result is
a structural protocol exposing exactly the four runtime-observation evidence
unions. The runner port, the executor, and the ADR-0026 adapter record are
unchanged; the adapter satisfies the joint port structurally.

The orchestration's obligations are fixed as:

- **Fail closed before any invocation.** A supplied run ID that the version 1
  trace contract would refuse returns the existing closed `invalid_run_id`
  trace-construction failure without preparing or invoking anything; the
  run-ID rule is the single shared trace-contract rule, never a duplicate. A
  load result whose decoding result is a failure returns that exact
  `BenchmarkSuiteJsonDecodingFailure` unchanged by identity, since no task
  can be enumerated.
- **Canonical sequential task flow.** Tasks are executed one at a time in
  the canonical suite task order. Each task flows through the existing
  preparers — task preparation under the `user_prompt_only` baseline,
  baseline-input preparation, run-specification preparation with the
  supplied runner configuration passed unchanged — and then through the
  existing executor, which alone invokes the runner.
- **Sequential invoke-then-take.** When and only when the run specification
  succeeded, the orchestration takes the invocation evidence exactly once,
  immediately after the executor returns and before any later invocation. No
  invocation is ever interleaved between an invoke and its take, and no take
  happens without a preceding invocation.
- **Closed fail-closed evidence for a broken chain.** A task whose chain
  cannot produce a boundary-crossing attempt stops the suite at that task
  and returns closed evidence without invoking any later task: a
  non-boundary-crossing executor result — a task-preparation,
  baseline-input, run-specification, or decoding failure — is returned
  exactly as the unchanged pass-through object. The two failure modes the
  orchestration itself introduces gain one new closed contract,
  `canonical_user_prompt_only_suite_execution` version 1, whose failure
  evidence carries only the format identity, the failed outcome, a closed
  reason, and the stable suite task ID: `missing_invocation_evidence` when
  taking the evidence after a boundary-crossing attempt raises, and
  `incompatible_invocation_evidence` when the runtime-observation contract
  refuses the taken evidence for that attempt. Both are sanitized: no
  exception text, endpoint, or evidence fragment crosses.
- **Boundary-crossing failures are not chain breaks.** A sanitized
  `UserPromptOnlyInvocationFailure` is a valid execution attempt; the suite
  continues, and the failed attempt with its taken evidence joins the sets
  exactly like a success.
- **Sets, then storage, unchanged.** After every task has one attempt and
  one observation, the orchestration constructs the canonical execution
  attempt set and runtime observation set from those exact objects and hands
  the completed observation set unchanged, by identity, with the explicit
  `run_id`, to the existing build-and-store coordinator, returning its
  result unchanged. The `run_id` is bound to evidence only there, at trace
  construction, exactly as ADR-0019 fixes. A set-construction refusal over
  orchestrator-assembled canonical pieces is an invariant breach surfaced as
  an ordinary exception, following the ADR-0023 precedent, never a closed
  result.

The complete closed result union is therefore: the unchanged decoding,
task-preparation, baseline-input, and run-specification pass-through
failures, the new closed suite-execution failure, and the unchanged
build-and-store result union (trace-construction failure or trace store
result).

## Constraints

- The preparation, run-specification, executor, invocation-result,
  execution-attempt, runtime-observation, observation-set, trace, trace-set,
  storage, and ADR-0026 adapter contracts remain unchanged; this decision
  only sequences them.
- The runner port and the executor's failure vocabulary are untouched; the
  evidence-taking port is a new application seam beside them, and the
  adapter's record and slot semantics remain exactly as ADR-0026 fixed them.
- The new closed reasons are exactly `missing_invocation_evidence` and
  `incompatible_invocation_evidence`; further suite-execution evidence joins
  only through a new decision.
- The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity remains fixed
  by the closed run-specification contract; the orchestration adds no
  representation of it and passes the supplied runner configuration to the
  existing preparer unchanged.
- The orchestration acquires no retry, recovery, resumption, partial-storage,
  parallelism, run-ID generation, logging, report, or CLI authority.
- This decision adds no code: the coordinator, the evidence-taking port and
  its structural evidence protocol, the suite-execution failure contract,
  the shared run-ID rule constant, and their tests are the next slice; YAML
  and CLI configuration, authentication, timestamps, lifecycle, retention,
  report, and CLI behavior remain future slices.

## Consequences

Positive:

- one complete benchmark suite run becomes a single application operation
  whose every judgment is already owned by an accepted contract; the
  orchestration decides sequencing only
- the ADR-0026 slot discipline is enforced structurally: one adapter
  instance, sequential tasks, take exactly once immediately after each
  boundary-crossing attempt
- a garbage run ID or undecodable suite costs nothing: both are refused
  before the first invocation with existing closed evidence
- the completed observation set reaches storage by identity, so the stored
  trace set preserves the exact executed evidence chain end to end

Negative:

- a chain break at task N discards the model work of tasks 1 through N−1,
  the direct price of ADR-0019's complete-set discipline
- the wide pass-through result union places outcome dispatch on the caller,
  consistent with every existing seam
- a misbehaving evidence source is reported only as the closed
  missing- or incompatible-evidence reason, with no diagnostic detail, by
  the sanitization discipline
- suite execution remains unreachable from the CLI until the deferred
  configuration and `smc benchmark run` slices land
