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

## Persistence decision

Only a complete version 1 trace set is stored, identified and owned by its
`run_id`. At most one trace set exists per run ID. Creating the exact same
object again is idempotent; a different object under an existing run ID returns
closed `already_exists` evidence and never replaces the completed run. Lookup
returns the exact stored object, closed `not_found` evidence, or a sanitized
closed failure. Adapter exceptions become `storage_unavailable`; invalid or
mismatched loaded objects become `invalid_stored_evidence`. No timestamp,
lifecycle, retention, retry, recovery, schema, or storage mechanism is selected.
