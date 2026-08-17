# ADR-0028 — User-Prompt-Only Benchmark Run Configuration and CLI

## Status

Accepted for the Phase 5 version 1 YAML configuration surface, composition
wiring, and CLI behavior of one production benchmark suite run under the
`user_prompt_only` baseline only. Authentication, timestamps, lifecycle,
retention, human scoring, report generation, `smc benchmark report`, and the
other baselines remain unresolved.

## Context

Every seam the run needs is implemented and closed, and each one was accepted
with configuration deliberately deferred. The ADR-0026 production adapter is
constructed from one explicitly supplied frozen
`OpenAiCompatibleRunnerEndpointConfiguration` — `base_url`,
`served_model_id`, `request_timeout_ms` — and reads no configuration. The
ADR-0027 orchestration accepts exactly one explicit `run_id`, one successful
`BenchmarkSuiteJsonLoadSuccess`, and one explicitly supplied runner
configuration, and reads no configuration file, environment variable, or CLI
value. The ADR-0023/0024 trace store is constructed from the resolved
`storage.benchmark_traces_path`, created and migrated only by `smc init`.
The explicit-path suite loader accepts one absolute path. The closed
run-specification contract admits exactly the canonical
`QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION`, which fixes the
immutable `unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity.

Three gaps remain: no configuration surface carries the runner endpoint
values, no CLI command reaches the orchestration, and no composition-root
builder constructs the production runner, storage, and orchestration from
loaded configuration. The CLI framework has fixed conventions this decision
follows: commands take a repository-root argument and `--format human|json`
through one `OutputWriter`, closed error categories map onto the closed
`ExitCode` table, `--debug` re-raises, and the CLI imports adapters only
through the composition root. ADR-0024 rejected a top-level `benchmark`
configuration section only as speculative while exactly one benchmark value
existed — storage — and explicitly reserved further benchmark configuration
for its own decision.

Alternatives considered and rejected:

- **Endpoint values as CLI flags or environment variables** are rejected.
  Base URL, served-model identifier, and timeout are deployment-stable
  workspace facts, exactly the kind every existing deployment value keeps in
  `.smc/config.yaml`; nothing in the runtime reads environment variables. The
  CLI boundary carries only per-run identity: the explicit run ID and the
  explicit suite document path.
- **Reusing the documented `llm` configuration sketch** is rejected. That
  section is an unimplemented Phase 6 context-building concern with a
  provider vocabulary of its own; the benchmark endpoint must stay
  independent of it so neither surface constrains the other.
- **Placing the endpoint fields under `storage`** is rejected: they are not
  persistence. With three non-storage benchmark values, the ADR-0024
  speculation objection no longer applies, and `benchmark` becomes the
  accepted benchmark configuration section.
- **A separate configuration-model endpoint record duplicating the adapter's
  field rules** is rejected. The adapter's frozen record is already the
  closed validation authority for the three values; a duplicate would let
  the two rule sets drift. The configuration model reuses the record itself,
  following the ADR-0027 shared-rule precedent.
- **Generating or defaulting the run ID at the CLI** is rejected. ADR-0019
  and ADR-0027 keep run-ID generation outside; the ID remains explicit
  caller-supplied evidence validated only by the orchestration's shared
  trace-contract rule.
- **CLI-configurable checkpoint or generation values** are rejected. The
  closed run-specification contract admits exactly the canonical constant;
  a flag could only reproduce it or produce closed
  `unsupported_configuration` evidence.
- **Initializing or migrating the benchmark trace database inside
  `smc benchmark run`** is rejected. ADR-0024 fixes `smc init` as the
  accepted creation moment and rejects lazy creation on first benchmark
  write. Instead, the composition-root builder fail-closes cheaply, before
  any model work, when the configured database file does not exist,
  mirroring the existing missing-artifact-index precondition precedent.
- **One exit code per closed outcome** is rejected. The result union is wide
  and grows only by decision; the machine-readable distinction belongs in
  the JSON payload, and the exit-code table stays one closed code per
  command family, following the existing CLI discipline.
- **Echoing failure diagnostics beyond the closed evidence** is rejected by
  the sanitized-failure discipline: no exception text, endpoint detail,
  document bytes, prompt text, or model output crosses the CLI boundary in
  a failure payload.

## Decision

### Configuration surface

`SmcConfig` gains one new top-level section: `benchmark`, a strict model with
exactly one field, `runner`, whose type is the adapter's own frozen
`OpenAiCompatibleRunnerEndpointConfiguration`. The loaded
`benchmark.runner` value is therefore validated by exactly the adapter's
closed field rules, and a violation fails closed as the loader's
`ConfigurationError`. The defaults are `base_url` `http://localhost:8000`,
`served_model_id` `unsloth/Qwen3.8-27B-NVFP4`, and `request_timeout_ms`
`3600000` — one hour, bounding each blocking socket operation across the
closed 32,768-token generation bound. Every field is defaulted, so the
configuration `schema_version` remains 1 and every existing configuration
file stays valid unchanged. The rendered default configuration emits the
three keys under `benchmark.runner`. The values are endpoint identity, never
path-like: the loader performs no project-root resolution on them. Binding
the configured served model to the immutable checkpoint remains the ADR-0026
deployment obligation; the configuration adds no weights-identity field.

### Composition root

Two builders join the composition root:

- `build_benchmark_suite_json_loader()` returns the existing explicit-path
  suite loader unchanged.
- `build_user_prompt_only_benchmark_run(root, transport=...)` resolves the
  repository root, loads `.smc/config.yaml`, and constructs the complete
  production chain: the ADR-0026 runner from the loaded `benchmark.runner`
  record passed unchanged, the ADR-0023 trace store from the resolved
  `storage.benchmark_traces_path`, the existing storage coordinator,
  trace-set builder, and build-and-store coordinator, and the ADR-0027
  `UserPromptOnlySuiteExecutionCoordinator` around that one runner instance.
  The `transport` parameter defaults to the production standard-library
  sender and exists as the accepted no-network test seam; the CLI never
  supplies it.

Before constructing anything that touches the database, the builder verifies
one precondition: the resolved `storage.benchmark_traces_path` is an
existing regular file. A missing file raises the new closed
`BenchmarkRunPreconditionError` with the closed code
`missing_benchmark_trace_database` and the corrective action: run
`smc init` to create and migrate the configured benchmark trace database.
The precondition is exactly file existence; schema-version and integrity
inspection remain owned by `smc doctor` (ADR-0025), and the run command
never creates, migrates, repairs, or deletes the database.

### CLI behavior

The CLI gains one `benchmark` command group with one command:

```bash
smc benchmark run [PATH] --run-id RUN_ID --suite SUITE_FILE [--format human|json]
```

`PATH` is the repository root, defaulting to `.` exactly as the existing
commands. `--run-id` is required and passed verbatim to the orchestration —
the CLI never generates, trims, or pre-validates it; the orchestration's
shared trace-contract rule is the single validation. `--suite` is required;
a relative value resolves against the repository-root argument, following
the `--tokenizer` precedent, and the loader receives one absolute path.

The command sequence is fixed: build the coordinator via the composition
root, load the suite document via the loader builder, and — only for a
`BenchmarkSuiteJsonLoadSuccess` — call
`execute(run_id, load_result, QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION)`.
The canonical constant is the only runner configuration the CLI ever
supplies. A `BenchmarkSuiteJsonLoadFailure` is a closed CLI outcome reported
without constructing an execution or invoking anything.

### Outcome, output, and exit codes

`ExitCode` gains exactly one new member: `BENCHMARK_RUN_FAILURE = 5`. The
closed mapping is:

- `UserPromptOnlyTraceSetStored` exits `SUCCESS` (0). The payload carries
  the command, a `stored` status, the run ID, the suite document path, and
  the stored task-trace count.
- Every other closed outcome exits `BENCHMARK_RUN_FAILURE` (5): the suite
  load failure, the pass-through decoding, task-preparation,
  baseline-input, and run-specification failures, the closed
  suite-execution failure, the trace-construction failure, the closed
  storage failure (`already_exists`, `storage_unavailable`,
  `invalid_stored_evidence`), and the builder's
  `missing_benchmark_trace_database` precondition. The payload names the
  closed result by its stable contract identity name, its outcome, its
  closed reason, and only the identifiers the closed evidence already
  carries — run ID, stable task ID, suite document path. Sanitized closure
  holds at the terminal boundary: no exception text, endpoint value,
  document bytes, prompt text, or model output is emitted.
- `ConfigurationError` keeps the existing `INVALID_CONFIGURATION` (2)
  mapping, and an unexpected exception keeps `GENERAL_FAILURE` (1) with the
  existing `--debug` re-raise discipline.

Output crosses the existing `OutputWriter` under `--format human|json`; the
human message states the same closed facts as the JSON payload.

## Constraints

- The ADR-0019 identity, ADR-0020 document, ADR-0021/0022/0023 storage,
  ADR-0024 location, ADR-0025 diagnostics, ADR-0026 adapter, and ADR-0027
  orchestration contracts remain unchanged; this decision only configures,
  composes, and exposes them.
- The adapter and orchestration stay configuration-blind behind their
  explicitly supplied values; configuration reading belongs to the loader
  and composition root only.
- The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity remains fixed
  by the closed run-specification contract; `benchmark.runner.served_model_id`
  is endpoint naming, never a weights identity or a verification of one.
- Run-ID generation, retry, recovery, resumption, parallelism, partial
  storage, logging, and report authority remain outside the CLI command.
- The configuration `schema_version` stays 1; the new section carries its
  defaults and imposes no migration on existing configuration files.
- The closed exit-code addition is exactly `BENCHMARK_RUN_FAILURE = 5`, and
  the closed precondition code is exactly
  `missing_benchmark_trace_database`; further codes join only through a new
  decision.
- This decision adds no code: the configuration section and defaults, the
  rendered-default keys, the precondition error, the two builders, the CLI
  group and command, the exit-code member, the payload mappings, and their
  tests are the next slice; `smc benchmark report`, authentication,
  timestamps, lifecycle, retention, human scoring, and report generation
  remain future slices.

## Consequences

Positive:

- one production benchmark suite run becomes reachable end to end from the
  CLI with every judgment owned by an already-accepted contract
- the endpoint is relocatable per workspace without a code change, and the
  configured record is validated by exactly the adapter's own closed rules
- a workspace that never ran `smc init` fails closed before any model work,
  and the sanitized-failure discipline holds through the terminal boundary
- the transport seam keeps the CLI slice fully testable without network
  access

Negative:

- one exit code covers every closed failure category, so scripts must read
  the JSON payload to distinguish outcomes
- the endpoint is exercised only at invocation time — no doctor check
  reaches the network — so a wrong base URL or served-model identifier
  surfaces as sanitized invocation failures inside an executed run
- the precondition checks only file existence, so a schema-version drift
  still surfaces as closed `storage_unavailable` evidence only after the
  suite's model work is spent; `smc doctor` remains the proactive check
- the one-hour default timeout lets a hung endpoint block a task for up to
  that long before its sanitized failure
