# ADR-0024 — Benchmark Trace Database Location, Configuration, and Wiring

## Status

Accepted for the Phase 5 version 1 benchmark trace database file location and
name, its configuration surface, the initializer wiring, and the packaging
force-includes for the benchmark migration resources only. Their
implementation, diagnostics coverage, timestamps, lifecycle, retention,
report, and CLI behavior remain unresolved.

## Context

ADR-0021, ADR-0022, and ADR-0023 are implemented: the production
`SQLiteUserPromptOnlyTraceSetStore` satisfies the accepted adapter contract
against the unchanged seam, and its `initialize` creates missing parent
directories and applies the packaged
`smc.adapters.persistence.benchmark_migrations` lineage at version 1. The
adapter is deliberately constructed from one explicitly supplied database
path and reads no configuration. Nothing yet decides where that file lives,
how the path is configured, or how the packaged migration resources ship.

Three gaps are open:

- **No location.** The artifact index has a configured home at the default
  `.smc/smc.db`; the benchmark trace database has none, so production wiring
  cannot construct the store.
- **No configuration surface.** `StorageConfig` carries only the artifact
  index `path`, resolved by the YAML loader against the resolved project
  root. The benchmark trace database path has no field, no default rendering,
  and no resolution or validation rule.
- **No packaging.** The wheel force-includes list exactly the four
  artifact-index migrations, so a wheel built today omits
  `001_user_prompt_only_trace_sets.sql` and the installed adapter cannot
  initialize a fresh database.

The initializer today materializes a complete workspace: fixed `.smc`
directories, the rendered default configuration, and the artifact-index
database created and migrated through one injected `Callable[[Path],
ArtifactIndexPort]` factory, with the database reported as created or
existing.

Alternatives considered and rejected:

- **Reusing `.smc/smc.db`** is settled by ADR-0022 and is not reopened:
  immutable benchmark evidence never shares the rebuildable index file.
- **A hardcoded unconfigurable path** is rejected. ADR-0023 fixes an
  explicitly supplied path on the adapter, the artifact-index precedent is a
  configured path, and `.smc/` is workspace-local ignored state: durable
  deployments must be able to relocate immutable evidence without a code
  change.
- **A new top-level `benchmark` configuration section** is rejected as
  speculative. Exactly one benchmark storage value exists, and `storage` is
  the accepted persistence surface; further benchmark configuration receives
  its own decision.
- **Lazy creation on first benchmark write only** is rejected. `smc init` is
  the accepted moment a workspace's databases are created and migrated;
  eager creation applies migrations at one predictable moment and gives
  future diagnostics an existing file to inspect. The adapter's idempotent
  `initialize` keeps both orders safe.

## Decision

The production benchmark trace database is one SQLite file named
`benchmark-traces.db`, located by default at `.smc/benchmark-traces.db`
under the configured project root, beside — never inside — the artifact
index file. The name carries the fixed domain term for the database and
stays stable across workspaces.

The configuration surface is one new field on the existing `StorageConfig`:
`benchmark_traces_path`, a `Path` defaulting to `.smc/benchmark-traces.db`.
The configuration `schema_version` remains 1: the field is defaulted, so
every existing configuration file stays valid unchanged. The rendered
default configuration emits the key under `storage`. The YAML loader
resolves a relative value against the resolved project root exactly as it
resolves `storage.path`, and rejects, as a fail-closed `ConfigurationError`,
a resolved benchmark trace database path equal to the resolved artifact
index path: the two databases never share a file.

The initializer wiring mirrors the artifact index exactly.
`FilesystemProjectWorkspace` gains a second injected factory that accepts
the database path and returns an initializable trace store; `initialize`
constructs it at the workspace default `.smc/benchmark-traces.db` and calls
its `initialize`, reporting the file as created or existing precisely as
`.smc/smc.db` is reported. The composition root's `build_initialize_project`
supplies `SQLiteUserPromptOnlyTraceSetStore` as that factory.
Initialization only creates missing files and applies forward migrations;
`smc init` on an existing workspace never resets, rewrites, or deletes
stored benchmark evidence. Production construction of the adapter outside
the initializer takes the resolved `storage.benchmark_traces_path` from
loaded configuration; the adapter itself stays configuration-blind behind
its explicitly supplied path.

The packaging force-includes follow the artifact-index discipline: every
numbered `.sql` resource of `smc.adapters.persistence.benchmark_migrations`
receives its own explicit entry in the wheel force-include table, beginning
with `001_user_prompt_only_trace_sets.sql`. Each future benchmark migration
adds its own entry in the slice that adds the migration.

## Constraints

- The ADR-0019 seam semantics, the ADR-0021 mechanism obligations, the
  ADR-0022 schema and lineage separation, and the ADR-0023 adapter contract
  remain unchanged; this decision only places, configures, and ships them.
- The adapter keeps its explicitly supplied path constructor and never reads
  configuration files; configuration resolution belongs to the loader and
  composition root.
- The resolved benchmark trace database path and the resolved artifact index
  path must differ; validation fails closed before any database is touched.
- The configuration `schema_version` stays 1; the new field carries its
  default and imposes no migration on existing configuration files.
- The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity remains fixed
  inside the closed document contract and gains no configuration or
  location-level representation.
- This decision adds no code: the configuration field, loader resolution and
  equality validation, default rendering, initializer and composition-root
  wiring, packaging entries, and their tests are the next slice; diagnostics
  coverage, timestamps, lifecycle, retention, cleanup, retry, recovery,
  report, and CLI behavior remain future slices.

## Consequences

Positive:

- the benchmark trace database has one authoritative configured location,
  materialized and migrated by `smc init` beside the artifact index
- built wheels will ship the benchmark migration resources once the
  packaging entries land, closing the current wheel-omission gap
- resetting or deleting the artifact index file cannot touch benchmark
  evidence, and a configured absolute path can relocate that evidence to
  durable storage without a code change
- the adapter implementation stays untouched and configuration-blind

Negative:

- the default location lives inside the ignored `.smc/` workspace state, so
  deleting that directory destroys local benchmark evidence; durable
  deployments must configure a path outside it, and retention remains
  future work
- the configuration surface, default configuration, and initializer each
  grow by one seam the implementation slice must cover with tests
- until the implementation slice lands, wheels still omit the benchmark
  migration and production wiring still cannot construct the store
