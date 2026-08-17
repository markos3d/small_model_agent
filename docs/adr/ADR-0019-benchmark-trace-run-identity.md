# ADR-0019 — Identify Benchmark Traces by Suite Run and Task

## Status

Accepted for Phase 5 version 1 benchmark trace identity.

## Decision

One explicitly supplied `run_id` identifies one execution of a complete benchmark
suite under one baseline. Each immutable task trace is identified by
`(run_id, task_id)`, and the task-keyed trace set is identified by `run_id`.
Task ID, suite ID, baseline identity, repository revision, execution attempt,
runtime observation, and model identity remain derived from their unchanged
canonical source objects; only `run_id` is newly supplied trace evidence.

## Consequences

Repeated executions of the same suite remain distinct, while all task traces
from one execution share a stable owner. A partial collection is not a version 1
trace set. Run-ID generation and production coordination remain outside the
trace contracts; callers must supply a non-empty canonical identifier.
