# ADR-0043 — Manually Selected Files Baseline Authority

## Status

Accepted for the Phase 5 `manually_selected_files` baseline. This decision
fixes the selection owner, external representation, suite/task/repository
binding, file order and loading bounds, prompt placement, failure closure, and
additive evidence lineage. It does not execute a model or alter version 1
`user_prompt_only` evidence.

## Context

Baseline C is intended to measure a knowledgeable human's repository-context
selection, not the benchmark ground truth and not SMC retrieval. The existing
benchmark suite contains required and forbidden paths for evaluation, but using
those paths as input would disclose the answer. It also has no field that can
carry an ordered human selection, and changing its version 1 schema would
invalidate accepted suite bytes.

A manual choice must therefore be explicit, reviewable, made before execution,
and bound to the same task and repository state as the benchmark. File order is
part of that choice because prompt position can affect a model; sorting it would
silently replace human judgment with application policy.

## Decision

### Selection authority and manifest

The authority is the human benchmark curator who prepares an explicit
`canonical_manual_file_selection_manifest` version 1 JSON document outside the
runtime. Authority is role-based only: version 1 records no person, credential,
timestamp, note, approval workflow, or mutable curator profile.

One manifest names exactly one existing `suite_id` and contains exactly one
entry for every suite task in canonical suite order. Each entry contains:

- the exact `task_id`;
- the exact task `repository_version`; and
- a non-empty ordered array of unique normalized repository-relative
  `selected_file_paths`.

The document uses strict keys, JSON strings and arrays, compact canonical JSON
with ASCII escaping and one terminal LF. Decoding accepts only its exact
format identity, rejects unknown or missing fields, booleans in integer
positions, duplicate task or file identities, empty selections, non-normalized
paths, and any mismatch with the explicitly supplied suite. It never infers,
sorts, expands, glob-matches, or supplements paths. Benchmark expected evidence
does not participate in validation or selection.

The manifest loader receives one explicit absolute path, performs a stable
regular-file read bounded to 1 MiB (1,048,576 bytes), permits an explicit
symlink only when its stable target is a regular file, and preserves the exact
source bytes and decoder result. Its source path is operational evidence, not
the selection identity and not CLI output on failure.

### Repository content and canonical input

For each task, repository materialization is an explicit caller-owned
prerequisite. The preparation receives a repository-root-bound content port and
an explicitly supplied observed 40-lowercase-hex Git `HEAD`; it verifies that
value against both the suite task and manifest entry before any selected file
is read. It performs no checkout, fetch, reset, discovery, or mutation.

Selected files are read strictly in declared order. Each must resolve without a
symlink to the same normalized path beneath the repository root, remain one
stable regular file through one bounded read, and decode as exact UTF-8. Each
file is bounded to 2 MiB (2,097,152 bytes), and the sum of selected file bytes
is bounded to 8 MiB (8,388,608 bytes). No content is trimmed, normalized,
truncated, excerpted, or omitted to meet a bound.

The additive input contract is
`canonical_manually_selected_files_baseline_input_preparation` version 1.
Success retains by identity the successful task preparation, manifest load and
decoded manifest, selected entry, observed repository revision, and every
ordered stable file result. Its exact system input is an independently named
`canonical_manually_selected_files_context_json` version 1 projection:

```json
{"selected_files":[{"path":"relative/path","content":"exact text"}]}
```

The projection uses declared order, ASCII escaping, compact separators, and
one terminal LF. The shown object describes the closed shape; real output may
contain any non-empty number of ordered file objects. Exact file bytes remain
source evidence and exact decoded contents appear once in the projection.

### Prompt placement

The future run specification uses the same immutable checkpoint and generation
settings as `user_prompt_only` and contains exactly:

1. one `system` message containing the complete unchanged canonical manual-
   context JSON text; and
2. one `user` message containing the unchanged `BenchmarkTask.prompt`.

It adds no prose, labels, expected evidence, pattern or knowledge material,
system instruction beyond the canonical JSON, or implicit repository content.

### Failure closure and precedence

Existing suite-load, decoder, and task-preparation failures pass through
unchanged. A successful task preparation for another baseline returns
`unsupported_baseline_identity` before manifest or repository access. Manifest
loading/decoding precedes suite reconciliation; suite/task/repository mismatch
precedes repository reads. File reads then fail in declared order, with each
file applying path, missing/non-file, symlink/escape, inaccessible, size,
changed-during-read, and UTF-8 checks. Aggregate size is checked after each
successful file. Inconsistent adapter evidence is last.

There is no partial success. A failure retains closed identities, the complete
successful upstream objects already accepted, safe normalized task/file
identity where needed, fixed bounds, and safe integer counts. It retains no
resolved path, host detail, exception, unread file bytes, rejected document
bytes, prompt, expected evidence, or partial canonical input in terminal CLI
output.

### Ownership and compatibility

A later additive CLI may accept `--selection-manifest` only when the selected
baseline is `manually_selected_files`; YAML configuration gains no selection
state. The manifest remains caller-owned input, while the eventual immutable
baseline trace must retain the accepted manifest and loaded-content lineage.
It must not enter or masquerade as
`canonical_user_prompt_only_trace_set` version 1.

The existing suite schema, configuration schema version 1, benchmark SQLite
schema version 3, exit codes 1–14, commands, outputs, trace documents,
completed sheets, scorer provenance, authentication, and registry behavior
remain unchanged until separately accepted additive implementation decisions.

## Consequences

The human baseline measures a real explicit selection without leaking the
suite's evaluation answer. Its ordering and exact content are reproducible,
and unavailable or unsafe evidence closes the baseline instead of falling back
or silently dropping a file. Curator identity and approval governance remain
external and cannot be inferred later.

This decision adds no model execution, network access, source mutation,
fallback, retry, truncation, credential behavior, scorer lifecycle, timestamp,
retention, threshold, grade, ranking, or immutable-evidence replacement.
