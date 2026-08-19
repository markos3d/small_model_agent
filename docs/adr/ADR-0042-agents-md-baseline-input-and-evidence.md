# ADR-0042 — AGENTS.md Baseline Input and Evidence

## Status

Accepted for the Phase 5 `agents_md` baseline. This decision fixes input
authority, repository continuity, bounded loading, prompt placement, failure
closure, and the additive evidence lineage. It does not execute a model or
alter the version 1 `user_prompt_only` lineage.

## Context

The benchmark documents baseline B as Qwen with a static `AGENTS.md`. A task
may name no target file, and its expected artifact paths are evaluation ground
truth that must never influence model input. Applying nested instruction-file
scope from expected evidence would leak the answer; concatenating every
repository instruction file would produce a different, repository-size-
dependent baseline. Treating absence as an empty file would silently collapse
baseline B into `user_prompt_only`.

The benchmark suite already pins every task to a repository revision. Existing
filesystem boundaries establish the required safety discipline: normalized
repository-relative identities, stable regular-file reads, repository
containment, exact UTF-8 content, explicit size bounds, and closed sanitized
failures.

## Decision

### Authority and identity

The only authoritative instruction input is the case-sensitive repository-root
path `AGENTS.md` in the materialized checkout whose `HEAD` equals the selected
task's exact `repository_version`. No ancestor outside the repository, nested
`AGENTS.md`, `AGENTS.override.md`, differently cased name, generated substitute,
CLI-supplied alternate, or benchmark expected-evidence field participates.

This single-file rule is the meaning of the documented static baseline. Nested
scope requires a known target before execution and is therefore deliberately
excluded from version 1 rather than guessed.

The additive contract identity is
`canonical_agents_md_baseline_input_preparation` version 1. Success retains by
identity the complete successful `BenchmarkTaskPreparationSuccess`, records the
fixed logical path, exact stable file bytes, exact decoded text, and the fixed
maximum. The task preparation supplies suite, task, baseline, and repository
revision continuity; the filesystem source supplies the instruction evidence.
Neither paths outside the repository nor host-resolved paths become evidence.

### Repository and loading boundary

Repository materialization is an explicit caller-owned prerequisite. The
preparer receives a repository-root-bound read port and an explicitly supplied
observed 40-lowercase-hex Git `HEAD`. It compares that value to the task's
`repository_version` before reading `AGENTS.md`. It does not check out, fetch,
reset, or otherwise mutate a repository.

`AGENTS.md` is read once as a stable regular file, without following a symlink.
The read is bounded to 1 MiB (1,048,576 bytes), decoded as strict UTF-8 without
normalization, trimming, BOM removal, newline conversion, or rewriting. Empty
or whitespace-only text is invalid because it supplies no instruction baseline.
The exact bytes and exact Python text both remain evidence; their consistency
is validated by strict UTF-8 re-encoding.

### Prompt placement

The future `agents_md` run specification uses the same immutable checkpoint and
deterministic generation settings as `user_prompt_only`. It contains exactly:

1. one `system` message whose content is the unchanged `AGENTS.md` text; and
2. one `user` message whose content is the unchanged `BenchmarkTask.prompt`.

No label, separator, path header, synthetic newline, chat-template text, or
expected evidence is inserted. This preserves instruction authority without
pretending the baseline is a compatibility mode of `user_prompt_only`.

### Failure closure and precedence

Existing decoder and task-preparation failures pass through unchanged. A
successful preparation for another baseline returns
`unsupported_baseline_identity` before repository access. For `agents_md`,
failure precedence is:

1. invalid or mismatched repository revision;
2. missing `AGENTS.md`;
3. symlink or other non-regular input;
4. inaccessible input;
5. oversized input;
6. input changed during the read;
7. invalid UTF-8;
8. empty instruction text;
9. inconsistent adapter evidence.

Failures retain only the successful task preparation, fixed logical path,
fixed maximum, closed reason, and any safe integer byte count needed to explain
the bound. They retain no resolved path, exception, host, file bytes, decoded
text, prompt, expected evidence, or rejected revision.

### Ownership, compatibility, and later implementation

The next slices may add the narrow read port, deterministic preparation,
separate run specification, OpenAI-compatible mapping, suite orchestration,
additive trace document and persistence identity, composition, CLI selection,
and deterministic unit, integration, architecture, and acceptance coverage.
The existing `smc benchmark run` command remains the `user_prompt_only`
command until a later additive multi-baseline CLI decision is implemented; no
existing output or exit code changes here.

The configuration schema remains version 1 and gains no field. The benchmark
SQLite schema remains version 3 until a later persistence ADR explicitly
allocates an additive migration. All version 1 `user_prompt_only` traces,
completed sheets, scorer provenance, reports, authentication, and registry
behavior remain byte- and semantics-unchanged.

## Consequences

Baseline B is deterministic and cannot leak expected artifact paths into
instruction discovery. A repository without an admissible root `AGENTS.md`
cannot produce this baseline and is reported as unavailable rather than
silently weakened. Repositories relying only on nested instruction files need
a future baseline version with an independently authoritative target-scope
source.

This decision adds no model execution, network access, repository mutation,
fallback, retry, truncation, credential behavior, scorer lifecycle, timestamp,
retention, threshold, grade, ranking, or immutable-evidence replacement.
