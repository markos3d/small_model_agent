# ADR-0025 — Benchmark Trace Database Diagnostics

## Status

Accepted for the Phase 5 version 1 `smc doctor` diagnostics coverage of the
benchmark trace database only. Its implementation, timestamps, lifecycle,
retention, report, and CLI behavior remain unresolved.

## Context

ADR-0024 is implemented: the benchmark trace database lives at the configured
`storage.benchmark_traces_path`, defaulting to `.smc/benchmark-traces.db`,
is created and migrated by `smc init` through the packaged
`smc.adapters.persistence.benchmark_migrations` lineage at version 1, and
ships in built wheels. ADR-0024 anticipated diagnostics by choosing eager
creation so future checks have an existing file to inspect; nothing yet
inspects it.

`smc doctor` today runs three seams. The configuration probe resolves
`.smc/config.yaml` into one `DiagnosticConfiguration` carrying the resolved
project root and artifact-index path. The environment probe checks the
Python runtime, project path, repository root, runtime directory, artifact
index path accessibility (`sqlite-path`), and traversal. The SQLite probe
emits `sqlite-runtime`, `sqlite-initialization` (packaged artifact-index
migrations initialize a fresh throwaway database at the current lineage
version), and `sqlite-schema` (the configured database file exists, its
`schema_version` bookkeeping is non-empty and contiguous, its current
version equals the supported artifact-index lineage version exactly, the
expected artifact-index tables exist, and `PRAGMA integrity_check` passes,
all over one read-only connection). Failed checks carry corrective actions,
and `DiagnoseProject` orders every check by one fixed name table.

The benchmark trace database is deliberately not the artifact index: it is
separately versioned immutable evidence (ADR-0022), so the existing
`sqlite-schema` check can never vouch for it, and its exact-version
discipline must run against the benchmark lineage, never the artifact-index
lineage.

Alternatives considered and rejected:

- **Extending `sqlite-schema` to also inspect benchmark tables** is
  rejected. The two databases version independently by ADR-0022; one check
  comparing two files against two lineages would blur which database failed
  and force shared corrective actions.
- **Duplicating `sqlite-runtime` per database** is rejected. One process has
  one SQLite runtime; a second identical check adds noise without evidence.
- **Reporting a missing benchmark trace database as a warning** is rejected.
  `smc init` is the accepted moment both workspace databases exist; a
  missing file is the same actionable defect the artifact index reports as
  failed, and fail-closed is the accepted discipline.
- **Deferring diagnostics until lifecycle and retention work** is rejected.
  ADR-0024 already ships and materializes the database; an uninspectable
  evidence store would leave wheel-packaging and migration regressions
  invisible to `smc doctor`.

## Decision

`smc doctor` gains exactly three benchmark-trace checks, mirroring the
artifact-index checks where the mirror is justified and diverging only in
lineage identity and wording:

- **`benchmark-traces-path`**, emitted by the environment probe beside
  `sqlite-path`, passes when the resolved benchmark trace database path has
  a readable, writable parent directory and the file is absent or a
  readable, writable regular file. Its corrective action is: set
  `storage.benchmark_traces_path` to a database file in a readable,
  writable directory.
- **`benchmark-traces-initialization`**, emitted by the SQLite probe,
  passes when the packaged benchmark migration lineage initializes a fresh
  throwaway database at the supported benchmark schema version, exactly as
  `sqlite-initialization` proves the artifact-index lineage. Its corrective
  action is: reinstall SMC with all packaged benchmark trace migrations.
- **`benchmark-traces-schema`**, emitted by the SQLite probe, passes when
  the configured benchmark trace database file exists, its `schema_version`
  bookkeeping is non-empty and contiguous, its current version equals the
  supported benchmark lineage version exactly (both newer and older fail),
  the expected tables `schema_version` and `user_prompt_only_trace_sets`
  exist, and `PRAGMA integrity_check` passes — all over one read-only
  connection. A missing file fails with: run `smc init` to create and
  migrate the configured benchmark trace database. An incompatible schema
  fails with: back up the benchmark trace database, then run `smc init` to
  apply forward migrations; restore a compatible backup if the schema is
  newer or malformed.

The expected-table and schema-version discipline runs only against the
separately versioned benchmark lineage: the supported version is the
packaged benchmark migration lineage version (currently 1), never the
artifact-index `SCHEMA_VERSION`, and the expected-table set is closed at
exactly the two ADR-0022 tables. Extra tables do not fail the check, exactly
as the artifact-index check tolerates them; a later benchmark migration
decides its own tables and updates the expected set in its own slice.

The evidence surface widens by one field: `DiagnosticConfiguration` carries
the resolved `benchmark_traces_path` beside the existing resolved artifact
index path, and the existing `resolved-paths` check message additionally
reports it. The existing probe port signatures are unchanged; the
environment and SQLite probes emit the new checks from their existing
`inspect` methods, and `DiagnoseProject`'s fixed name table orders
`benchmark-traces-path` immediately after `sqlite-path` and
`benchmark-traces-initialization` and `benchmark-traces-schema` immediately
after `sqlite-schema`.

Diagnostics never mutate evidence: the schema check connects read-only, the
initialization check touches only a throwaway temporary database, and no
check creates, migrates, repairs, re-encodes, or deletes the configured
benchmark trace database or any stored document.

## Constraints

- The ADR-0019 seam semantics, the ADR-0021 mechanism obligations, the
  ADR-0022 schema and lineage separation, the ADR-0023 adapter contract,
  and the ADR-0024 location, configuration, and wiring remain unchanged;
  this decision only inspects what they ship.
- The three check names, their probe assignment, their report order, and
  their corrective actions are fixed; further benchmark diagnostics join
  only through a new decision.
- The benchmark checks compare only against the packaged benchmark
  migration lineage version; the artifact-index checks and their lineage
  remain untouched.
- Diagnostics acquire no write, migration, repair, or deletion authority
  over the configured benchmark trace database.
- The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity remains fixed
  inside the closed document contract and gains no diagnostic
  representation.
- This decision adds no code: the checks, the `DiagnosticConfiguration`
  field, the ordering entries, and their tests are the next slice;
  timestamps, lifecycle, retention, cleanup, retry, recovery, report, and
  CLI behavior remain future slices.

## Consequences

Positive:

- a broken or missing benchmark trace database, a wheel missing the
  benchmark migrations, and a version drift between installed runtime and
  stored evidence all surface as named, actionable `smc doctor` failures
- benchmark evidence is diagnosed without ever being opened for writing,
  preserving the immutability discipline
- the two databases keep independent exact-version diagnostics, so neither
  lineage forces the other through its migrations

Negative:

- `smc doctor` grows three checks and a wider configuration evidence
  surface the implementation slice must cover with tests
- every future benchmark migration must update the supported version and,
  when it adds tables, the closed expected-table set
- a workspace that never runs benchmarks still fails doctor when its
  benchmark trace database is missing, because `smc init` is the accepted
  creation moment for both databases
