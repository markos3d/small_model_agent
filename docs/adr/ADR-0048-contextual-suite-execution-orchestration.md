# ADR-0048 — Contextual Suite Execution Orchestration

## Status

Accepted for Phase 5 baselines B–D through completed runtime-observation sets. Trace-set
construction, run-ID binding, persistence, CLI composition, and repository provisioning
remain additive later decisions.

## Context

The three contextual baselines now share closed run-specification, runner, invocation,
attempt, and observation contracts, but their input preparations require different local
evidence. A suite may contain tasks pinned to different repository revisions. The
orchestrator must neither mutate a checkout nor assume every task can be prepared from one
working tree, and it must preserve the manual and SMC plan authorities rather than infer
inputs.

## Decision

Add `ContextualBaselineSuiteExecutionCoordinator`. Its operation accepts one successful
suite load, one explicit B–D baseline identity, the unchanged canonical runner
configuration, one contextual task-input preparation port, and one evidence-taking
contextual runner. It returns either the exact first upstream failure, one closed suite
execution failure, or one complete canonical contextual runtime-observation set.

The task-input preparation port accepts the exact `BenchmarkTaskPreparationSuccess` for
the current canonical suite task and returns the existing contextual preparation result
union. It is the seam at which baseline-specific composition supplies the already
materialized pinned repository, AGENTS.md source, manual manifest/files, or SMC plan,
scan, inventories, content reader, and tokenizer. The port may not check out, fetch,
mutate, infer, or consult expected evidence. The coordinator verifies that every success
retains the exact task preparation object before invocation.

Tasks run sequentially in canonical suite order. For each task the coordinator prepares
the task under the explicit baseline, obtains its contextual input through the port,
prepares the shared contextual run specification, invokes exactly once through the shared
executor, immediately takes invocation evidence exactly once, and creates the exact task
attempt and runtime observation. A sanitized invocation failure remains a valid
boundary-crossing attempt and does not stop later tasks.

Any decoding, task-preparation, input-preparation, or run-specification failure passes
through unchanged and stops the suite before later invocation. The additive
`canonical_contextual_baseline_suite_execution` version 1 failure has only two reasons:
`missing_invocation_evidence` when take raises after a boundary crossing, and
`incompatible_invocation_evidence` when the canonical observation refuses the taken
evidence. It retains only the stable task ID and emits no exception, prompt, output,
endpoint, path, adapter, host, repository, or evidence fragment.

After every task has one attempt and observation, the coordinator builds the canonical
attempt and observation sets and returns the observation set unchanged. Set refusal over
coordinator-built canonical pieces is an invariant breach, not a new closed outcome. No
run ID enters yet: the later additive contextual trace-set decision owns run identity and
atomic storage without changing this completed observation boundary.

## Consequences

All B–D suites gain one deterministic execution flow without repository mutation or
baseline-erasing unions. Production composition can provide revision-keyed immutable
repositories through three real adapters at the task-input seam. The single-slot evidence
discipline is enforced, while trace JSON, persistence, CLI wiring, retries, resumption,
parallelism, timestamps, and empirical execution remain outside this decision.
