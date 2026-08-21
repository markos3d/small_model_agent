# 10 — Benchmark and Observability

## 1. Objective

Prove whether SMC improves Qwen 27B on real repository tasks.

## 2. Baselines

A. Qwen 27B with user prompt only  
B. Qwen 27B with AGENTS.md  
C. Qwen 27B with manually selected files  
D. Qwen 27B with SMC context packet  

## 3. Benchmark task set

Create 20–30 tasks from real work:

- Angular component modification
- Angular form
- NgRx change
- SCSS change
- Spring endpoint
- service-layer modification
- repository query
- PostgreSQL migration
- cross-stack feature
- bug investigation
- refactoring plan

Store expected evidence, not only expected code.

The initial `canonical_benchmark_task` version 1 domain contract defines the
smallest task boundary needed to begin that set. Each immutable task pins a
stable task ID, one category from the list above, the exact prompt, a repository
version, and expected retrieval evidence: required artifact paths, forbidden
artifact paths, required knowledge IDs, and required approved-pattern IDs.
Required and forbidden paths are normalized, deterministic, and disjoint.

This is an in-memory contract only. It does not select a task-file encoding or
loader, define a suite manifest, run a baseline, store a trace, generate a
report, register CLI behavior, or invoke a model. It is independent of every
Markdown and JSON context-rendering identity and evidence chain.

## 4. Metrics

### Retrieval

- precision of included artifacts
- recall of required artifacts
- forbidden artifact inclusion rate
- approved pattern inclusion rate
- context token count

The next bounded contract is also complete. The immutable
`canonical_benchmark_retrieval_observation` version 1 contract accepts only
explicitly supplied artifact paths, knowledge IDs, and approved-pattern IDs;
it does not inspect a retrieval result or any Phase 4 object. The
`exact_benchmark_retrieval_scorer` version 1 compares that observation with one
`BenchmarkTask.expected_evidence` and records the identities and integer counts
behind each exact numerator and denominator:

- selected-file precision: required artifact paths observed / all artifact paths observed
- required-artifact recall: required artifact paths observed / required artifact paths
- forbidden artifact inclusion: forbidden artifact paths observed / all artifact paths observed
- required-knowledge inclusion: required knowledge IDs observed / required knowledge IDs
- approved-pattern inclusion: required approved-pattern IDs observed / required pattern IDs

An empty denominator is preserved as exact `0/0` evidence; this contract does
not invent a floating-point value or pass/fail policy. It adds no task loading,
suite discovery, persistence, runner, report, CLI, model, context-token, or
rendering behavior.

The adjacent immutable `canonical_benchmark_suite` version 1 contract is also
complete as an in-memory boundary over explicitly supplied `BenchmarkTask`
values. A stable explicit suite ID identifies each non-empty suite. Duplicate
task IDs are rejected, and tasks are deterministically ordered by task ID while
each supplied task object, repository version, and expected-evidence value is
preserved unchanged. The suite is independent of retrieval scoring and every
Phase 4 or context-rendering object. It defines no task-file encoding or
loading, filesystem or package discovery, persistence, baseline runner, score
aggregation, report, CLI, model behavior, context-token count, or runtime
observation.

The immutable `canonical_benchmark_retrieval_observation_set` version 1
contract now binds explicitly supplied `BenchmarkRetrievalObservation` values
to exactly one task ID each for one explicitly supplied `BenchmarkSuite`.
Duplicate, missing, and unknown task IDs are rejected, and bindings follow the
suite's canonical task order. The complete suite, tasks, repository pins,
expected evidence, and observation values are preserved unchanged. This is an
in-memory contract only: it performs no scoring or aggregation and adds no
loading, discovery, persistence, runner, report, CLI, model, context-token,
runtime-observation, or rendering behavior.

The adjacent deterministic `canonical_benchmark_retrieval_score_set` version 1
contract scores that complete in-memory observation set without changing it.
For each canonical suite task/observation pair, it delegates independently to
`exact_benchmark_retrieval_scorer` version 1 and retains the resulting
`BenchmarkRetrievalScore` under the same task ID and canonical suite order.
The supplied suite, tasks, repository pins, expected evidence, observation
bindings, and observations remain unchanged, as do every per-task scorer
identity and numerator/denominator evidence record. No metric or score
aggregation, average, floating-point value, threshold, loading, discovery,
persistence, runner, report, CLI, model, context-token, runtime observation, or
rendering behavior is introduced.

The exact deterministic
`canonical_benchmark_retrieval_micro_aggregation` version 1 contract now gives
that complete score set its smallest suite-level interpretation. For each of
the five retrieval metrics it sums every task-level integer numerator and
denominator independently. Task-level `0/0` evidence therefore contributes
exactly `+0/+0`; it is neither assigned a value nor removed by a separate
applicability policy. The complete supplied `BenchmarkRetrievalScoreSet` and
all nested suite, task, repository-pin, expected-evidence, observation,
scorer-identity, identity-set, and count evidence remain unchanged. The result
contains no floating-point value, average, threshold, loading, persistence,
runner, report, CLI, model, context-token, runtime-observation, or rendering
behavior.

The immutable `canonical_benchmark_retrieval_aggregation_set` version 1
contract now binds a non-empty explicitly supplied subset of completed micro
aggregations to the four closed baseline identities `user_prompt_only`,
`agents_md`, `manually_selected_files`, and `smc_context_packet`. Bindings are
unique and canonically ordered in that documented A–D order. Every supplied
`BenchmarkRetrievalMicroAggregation`, its complete score set, and every nested
suite, task, observation, score, identity-set, and integer count record remain
unchanged. All bindings must preserve the same exact benchmark suite. The
contract does not require all four baselines to have been completed and does
not compare them, calculate relative improvement, assign values to empty
denominators, introduce floating-point values or thresholds, or add loading,
discovery, persistence, runners, reports, CLI, model, context-token,
runtime-observation, or rendering behavior.

The immutable `canonical_benchmark_retrieval_comparison_set` version 1 contract
preserves that complete aggregation set unchanged and emits exactly one
comparison for every unique unordered pair of explicitly supplied baselines. A
single supplied baseline emits no pairs. Each pair and the pair collection use
the documented A–D baseline order; absent AGENTS.md or SMC context does not
change coverage because only explicitly supplied aggregation identities matter.
For selected-file precision, required-artifact recall, required-knowledge
inclusion, and approved-pattern inclusion, a greater exact ratio is better; for
forbidden-artifact inclusion, a smaller exact ratio is better. Positive
denominators are compared exactly by integer cross multiplication. If either
denominator is zero, the metric outcome is `not_comparable`, with both exact
count records preserved and no value assigned to the zero denominator. The
contract calculates no percentage or relative improvement, introduces no
floating-point value or threshold, and adds none of the loading, execution,
persistence, reporting, CLI, model, runtime, context-token, or rendering
behavior excluded above.

The adjacent immutable `canonical_benchmark_suite_json` version 1 document
contract and pure in-memory serializer define the first task-file encoding for
one explicitly supplied `BenchmarkSuite`. The canonical field order is
`format_identity`, `suite_id`, and `tasks`; nested format, task, and
expected-evidence objects follow their existing declared contract order, and
all collections retain their existing canonical domain order. The serializer
uses compact separators, ASCII JSON escaping, UTF-8 encoding, and exactly one
terminal LF. Its result preserves the complete supplied suite and every nested
object unchanged. This Phase 5 identity and evidence are independent of
Markdown, Phase 4 objects, and both context-rendering lineages. The contract
adds no loading, filesystem or package discovery, persistence, baseline
runner, report, CLI, model, human evaluation, context-token or runtime
observation, retry, fallback, recovery, truncation, omission, reallocation,
stored-context connection, or explain-context behavior.

The immutable `canonical_benchmark_suite_json_decoder` version 1 result
contract and pure in-memory decoder consume only explicitly supplied bytes.
Success requires the byte-exact canonical version 1 JSON document, preserves
those complete bytes unchanged, and returns a validated `BenchmarkSuite`.
UTF-8 is approved only at this boundary; a BOM, malformed UTF-8, malformed
JSON, duplicate object key, unsupported suite or task identity, schema failure,
and semantically valid but noncanonical JSON each produce closed deterministic
failure evidence. Noncanonical evidence retains both the complete input bytes
and exact canonical replacement bytes. The decoder normalizes no input and
adds none of the loading, discovery, persistence, execution, reporting, CLI,
model, evaluation, runtime, context-token, or rendering behavior excluded
above.

The adjacent immutable `canonical_benchmark_suite_json_loader` version 1 result
and read-only filesystem adapter accept exactly one explicit absolute `Path`;
they do not derive a repository-relative identity or search for a package. An
explicit symlink is followed to its target, which must be a regular file. The
adapter reads raw bytes with a fixed 2 MiB bound and compares file mode, device,
inode, size, and modification evidence for the path and opened file before and
after the read. Closed failures distinguish missing, non-regular, inaccessible,
changed-during-read, and oversized inputs without retaining host exception text.
A stable read passes the same complete bytes to the existing decoder and retains
its complete result object unchanged, whether decoding succeeds or fails. This
boundary adds none of the discovery, persistence, execution, reporting, CLI,
model, evaluation, runtime, context-token, Markdown, or context-rendering
behavior excluded above.

The immutable deterministic `canonical_benchmark_task_preparation` version 1
contract now prepares exactly one explicitly selected task from one successful
canonical loader result for one of the four existing baseline identities.
Preparation is per task because later observations and traces are task-keyed;
the suite remains unchanged source evidence rather than an execution unit. A
decoder failure passes through unchanged. An unknown explicit task ID returns
closed evidence containing that ID and every available task ID in canonical
suite order. Success preserves the complete loader, byte, decoder, suite,
selected-task, repository-pin, and expected-evidence chain by identity. It adds
no repository materialization, baseline or model execution, context assembly,
runner configuration, observation, persistence, report, CLI, retry, fallback,
recovery, truncation, omission, reallocation, or rendering behavior.

The immutable deterministic
`canonical_user_prompt_only_baseline_input_preparation` version 1 contract now
projects exactly one successful `user_prompt_only` task preparation into a
baseline input equal to `BenchmarkTask.prompt`, byte-for-byte as the existing
Python string value. It preserves the complete preparation, loader-byte,
decoder, suite, selected-task, repository-pin, expected-evidence, and baseline
identity chain by identity. No system prompt, repository content, or other
context is permitted. A successful preparation for another baseline returns a
closed `unsupported_baseline_identity` failure; existing task-preparation and
decoder failures pass through unchanged. Model identity, model parameters,
system-message policy, invocation transport, timeouts, runtime limits, and
observation capture remain future executable-runner configuration. This slice
adds no execution, checkout or materialization, discovery, loading, context
construction, persistence, trace, report, CLI, retry, fallback, recovery,
truncation, omission, reallocation, stored-context, explain-context, Markdown,
or rendering behavior.

The immutable deterministic `canonical_user_prompt_only_run_specification`
version 1 contract prepares exactly one future invocation from a successful
user-prompt-only baseline input. The model weights are
`unsloth/Qwen3.8-27B-NVFP4` at
immutable Hugging Face revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`; this identity is deliberately
separate from the tokenizer artifact digest. The invocation contains no system
message, records system-prompt absence as `null`, and contains exactly one
`user` message whose content is the unchanged baseline input. Greedy decoding,
thinking enabled, and a 32,768-new-token output bound are the complete runner
configuration. The model's native 262,144-token context remains checkpoint
metadata. Any noncanonical well-formed configuration produces closed
`unsupported_configuration` evidence. Baseline-input, task-preparation, and
decoder failures pass through unchanged. Provider and transport selection,
adapter parameter mapping, tokenizer and chat-template execution,
context-window enforcement, timeouts, hardware, dtype and quantization,
batching, stop-token mechanics, response capture, observations, and execution
remain future runtime behavior. No checkout, discovery, loading, context
construction, persistence, trace, report, CLI, retry, fallback, recovery,
truncation, omission, reallocation, stored-context, explain-context, Markdown,
or rendering connection is added.

The adapter-neutral `canonical_user_prompt_only_invocation_result` version 1
contract establishes the first executable runner seam for exactly one
successful canonical user-prompt-only run specification. Its injected port
accepts that exact specification and returns immutable response evidence that
must echo the same specification object plus a non-empty raw output string.
Success retains the entire run-specification, baseline-input, task-preparation,
loader-byte, decoder, suite, task, repository-pin, and expected-evidence chain
by identity. Existing run-specification and preparation failures pass through
unchanged without runner access. Runner exceptions and inconsistent, missing,
invalid, or empty outputs produce closed sanitized failure reasons; exception
text is not retained. Runtime/provider identity and version, elapsed time,
token counts, stop reasons, and other observations remain deferred because this
contract records the model output rather than a runtime observation. The seam
is exercised only by a deterministic injected test double and adds no
production adapter, model or weights access, transport, persistence, trace,
report, CLI, retry, fallback, recovery, truncation, omission, reallocation, or
context-rendering connection.

The immutable `canonical_user_prompt_only_invocation_result_set` version 1
contract collects exactly one successful canonical invocation result for every
task of one explicitly supplied suite. Each explicit task binding must match
the task reached through its preserved invocation, run-specification,
baseline-input, and task-preparation chain. The set rejects duplicate, missing,
unknown, mismatched, noncanonical, and disconnected evidence, then exposes
bindings in canonical suite task order. Each decoder chain must point to the
exact supplied suite object and matching task object, use the
`user_prompt_only` baseline, and retain the exact pinned Qwen3.8 checkpoint.
All nested results, preparations, loader bytes, decoder results, tasks,
repository pins, and expected evidence remain unchanged and identity-preserved.
Failures belong to a later execution-attempt set. Runtime identity, elapsed
time, token counts, and stop reasons remain future observations. The set is
purely in memory and performs no runner invocation.

The immutable `canonical_user_prompt_only_runtime_observation` version 1
contract records explicitly supplied runtime evidence for exactly one
already-created canonical user-prompt-only execution attempt. It preserves the
complete `UserPromptOnlyTaskExecutionAttempt` object and every supplied evidence
object by identity and introduces no separate attempt ID beyond the existing
suite task ID. Both successful and sanitized failed boundary-crossing attempts
are observable; upstream failures that never crossed the runner boundary remain
outside this contract.

The API evidence is deliberately limited to what the available OpenAI-compatible
interface reports. It identifies the protocol as `openai_compatible`, retains
the API-reported `vllm` runtime identity, and, when present, retains the complete
opaque `system_fingerprint` plus its matching semantic runtime version. No
provider identity is inferred. Missing version evidence is represented only by
the closed `unavailable_from_api` or `unavailable_due_to_failed_attempt` reasons.

Elapsed time is caller-observed monotonic runner duration in whole milliseconds,
bounded from zero through the signed 64-bit maximum. A successful attempt
requires elapsed-time evidence; a failed attempt may explicitly record that the
measurement was unavailable. The contract validates this supplied value and
performs no timing itself.

Available token counts are the complete `usage.prompt_tokens`,
`usage.completion_tokens`, and `usage.total_tokens` reported by the
OpenAI-compatible API. They are non-negative signed-64-bit integers and total
must equal prompt plus generated counts; generated count may not exceed the
canonical run's `max_new_tokens`. The tokenizer identity remains explicitly
`unavailable_from_api`, without changing the existing Qwen3.5 estimators or
claiming a confirmed Qwen3.8 tokenizer artifact. Missing complete usage is
closed unavailable evidence rather than a local estimate.

Version 1 accepts only API `finish_reason` values `stop` and `length`, with an
explicitly null additional `stop_reason`. Both are compatible with a successful
non-empty invocation result; `length` records the runtime output bound rather
than changing the invocation outcome to failure. Failed attempts may retain
available termination evidence or use the closed failed-attempt unavailable
reason. Other finish reasons, non-null stop details, partial or inconsistent
counts, invalid bounds, and outcome-inconsistent unavailable reasons fail
closed. Construction performs no runner invocation, clock access, tokenization,
filesystem or model access, persistence, trace storage, reporting, or CLI work.

The immutable `canonical_user_prompt_only_runtime_observation_set` version 1
contract completes the task-keyed in-memory boundary over one already-created
canonical `UserPromptOnlyExecutionAttemptSet` and explicitly supplied
already-created observations. Each observation derives its only version 1 key
from its preserved source attempt's suite task ID. The set requires exactly one
observation for every attempt, rejects duplicate, missing, unknown, mismatched,
noncanonical, and disconnected evidence, and exposes observations in canonical
execution-attempt-set task order.

The complete supplied attempt set, every task attempt, every runtime
observation, and all nested evidence remain unchanged and preserved by object
identity. Successful and sanitized failed attempts retain the completed
single-attempt evidence rules without adding a new attempt identity. The set
performs no invocation, timing, tokenization, filesystem or model access,
aggregation, persistence, trace storage, reporting, or CLI work. Baseline trace
identity, model-result evidence, storage, human scoring, and reporting remain
future Phase 5 boundaries.

The immutable `canonical_user_prompt_only_trace` version 1 contract records one
task trace within one explicitly identified benchmark suite run. The caller
supplies the run ID as new trace evidence; the task ID is derived only from the
unchanged execution attempt, making `(run_id, task_id)` the trace key. The trace
preserves the exact already-created attempt and runtime observation by object
identity and requires the observation to point to that same attempt. All suite,
baseline, repository-revision, model, invocation, and runtime evidence remains
nested source evidence rather than duplicated trace fields. Construction is
purely in memory and adds no runner, clock, tokenization, model, filesystem,
aggregation, persistence, storage, reporting, or CLI work.

The immutable `canonical_user_prompt_only_trace_set` version 1 contract closes
the in-memory suite-run boundary over one already-created canonical runtime
observation set and exactly one already-created task trace per observation. Its
identity is the explicitly supplied run ID shared by every trace. It rejects
duplicate, missing, unknown, mismatched, noncanonical, disconnected, and
mixed-run evidence, then exposes traces in the source observation set's
canonical task order. The complete observation set, attempt set, suite, every
attempt, observation, trace, and all nested evidence remain unchanged and
object-identity-preserved. It performs no aggregation, persistence, storage,
reporting, runner, clock, tokenization, filesystem, model, or CLI work.

The persistence-neutral trace-storage seam stores and reads only a complete
canonical user-prompt-only trace set under its run ID. It uses immutable-create
semantics: creating the exact same object again is idempotent, while a different
object under an occupied run ID returns closed `already_exists` evidence and
does not replace the completed run. Reads preserve a found trace set by object
identity or return closed `not_found`; adapter exceptions and invalid stored
evidence map to sanitized closed reasons without exception text. The seam adds
no adapter, SQLite schema, migration, filesystem persistence, timestamp,
lifecycle, retention, retry, recovery, reporting, or CLI behavior.

### Model result

- plan correctness
- company rule compliance
- architecture compliance
- invented file rate
- mock data leakage
- unnecessary file modification count
- human correction time

### Runtime

- total latency
- embedding latency
- reranking latency
- model latency
- tool call count
- repeated tool calls
- context size

## 5. Trace model

Every run records:

```yaml
run_id: run_123
task_id: task_123
baseline: smc
repository_version: abc123
retrieval:
  candidates: 85
  included: 9
  excluded_for_quality: 6
context_tokens: 8420
model:
  provider: vllm
  model: qwen-27b
  latency_ms: 22000
result:
  score: pending_human_review
```

## 6. Human evaluation rubric

Score 0–4:

- task understanding
- selected files
- selected patterns
- rule compliance
- plan feasibility
- risk awareness

The version 1 human scoring sheet is the editable, read-only projection of one
complete stored `user_prompt_only` trace set. Its document identity is
`canonical_user_prompt_only_human_scoring_sheet_json` version 1. The sheet
projects the run and suite identities, the `user_prompt_only` baseline, the
exact `unsloth/Qwen3.8-27B-NVFP4` weights identity at immutable Hugging Face Git
revision `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`, and one canonical task item
per stored trace. Each item carries an explicit `(run_id, task_id)` trace
identity, task category, prompt, repository version, complete expected
evidence, exact successful model output or sanitized invocation-failure reason,
and the six rubric fields above. A rubric field is `null` while unscored and a
strict integer from 0 through 4 when scored.

The generated UTF-8 JSON is pretty printed for human editing and emitted by
`smc benchmark scoring-sheet [PATH] --run-id RUN_ID` on standard output. It
omits source paths, internal contract identities, fixed invocation details,
runtime observations, storage details, reviewer metadata, timestamps, notes,
totals, and report state. Version 1 produces only a blank editable sheet; it
does not ingest, authenticate, persist, aggregate, or report completed human
scores. Human rubric scores are not retrieval observations, exact retrieval
scores, numerator/denominator evidence, or retrieval aggregations, and no
conversion between those contracts exists.

This contract is now implemented at the read-only stored-trace seam. The
deterministic projection validates the complete canonical trace set and emits
the exact version 1 document; strict rubric models reject booleans, floats, and
integers outside 0–4. The application producer validates the explicit run ID
with the shared trace rule, performs one existing storage-coordinator lookup,
passes its closed absence and failure evidence through unchanged, and preserves
the found trace set by identity. The composition root opens only the configured
existing benchmark trace database, and `smc benchmark scoring-sheet` emits the
document directly without constructing a runner or granting network access.
Unit and acceptance tests cover exact fixture bytes, score bounds, canonical
source validation, identity-preserving lookup, early invalid-ID refusal,
closed lookup failures, stdout success, sanitized stderr failures, and the
non-creating missing-database precondition.

A **completed human scoring sheet submission** is the version 1 operation that accepts
one explicit scoring-sheet file, ingests its exact canonical bytes against authoritative
stored traces, and immutably persists the accepted completed sheet. Its filesystem source
identity is the caller's explicit absolute path; that path is operational evidence only
and never becomes the sheet or storage identity. The run ID remains the sole persisted
identity and owner. Byte-identical repeated submission is idempotent, while different
valid completed bytes for an occupied run ID are an immutable conflict and are never a
correction or replacement.

The submission loader follows an explicit symlink only to a stable regular-file target
and performs one bounded 64 MiB read. It retains no sensitive bytes on filesystem failure.
`smc benchmark submit-scoring-sheet [PATH] --sheet SHEET_FILE [--format human|json]`
composes that loader with the existing ingestion and persistence modules. Submission does
not identify a scorer, establish a time, create lifecycle state, aggregate scores,
calculate correction time, generate a report, or combine human judgments with automated
retrieval evidence.

A **human scoring authority** is the authenticated principal responsible for all six
completed rubric judgments in one immutable completed scoring sheet. Authentication of
that authority is established by the implemented ADR-0038 authenticated-submission
boundary: one explicitly selected, bounded, stable opaque proof is matched offline by
SHA-256 digest against the configured `local_human_scorer_authentication_registry`
version 1. A unique match yields only canonical issuer and principal identifiers. Proof
bytes and paths, registry bytes and paths, digests, rejected claims, adapter details, and
host details are neither benchmark evidence nor CLI output. The legacy unauthenticated
submission remains unchanged.

A **human scorer identity** is the implemented `canonical_human_scorer_identity` version
1 issuer-and-principal pair derived only from authenticated-principal evidence. ADR-0039
is implemented by authenticated submission creating the unchanged completed-sheet bytes
and one exact `canonical_user_prompt_only_human_scorer_provenance` version 1 document in
the same SQLite transaction. The provenance is an immutable run-owned binding for the
complete sheet; exact repeated pairs are idempotent, while different or partially
occupied state fails closed. Existing legacy sheets remain valid and unattributed and
cannot acquire provenance post hoc. Existing scoring-sheet, report, aggregation,
comparison, and comparison-report contracts neither infer nor display scorer identity;
the separate `smc benchmark report-scorer-provenance` command exposes the canonical
binding.

ADR-0040 keeps proof generation and custody outside SMC, and Slice 37 implements its
narrow initialization operation for an absent registry. It creates only the exact compact
version 1 one-issuer, one-principal registry already accepted by the authentication
adapter, refuses every existing destination without inspection or repair, and emits no
proof, digest, path, or identifier. `smc init` and `smc doctor` remain outside credential
provisioning, and registry growth and credential lifecycle remain future decisions.

## 7. MVP success threshold

ADR-0041 distinguishes local benchmark readiness from empirical Phase 5 completion.
The deterministic `user_prompt_only` foundation and its human-evidence custody are ready,
but none of the criteria below is satisfied by contract coverage or test doubles alone.
They require one accepted real-work suite executed comparably under all four documented
baselines. ADR-0042 through ADR-0044 now define the other three input authorities and
evidence lineages, and their first preparation seams are implemented. The AGENTS.md path
uses only a bounded stable root file from the pinned revision; the manual path uses an
explicit canonical curator manifest and exact ordered bounded file contents; the SMC path
uses only the exact successful within-budget Phase 4 JSON rendering for the same task and
revision. Its canonical plan, exact decoder, stable bounded loader, suite/task/repository
reconciliation, and composition into the unchanged Phase 4 JSON use case are implemented.
They neither enter nor alter the version 1 `user_prompt_only` trace lineage.

The additive contextual run specification and ADR-0045 production runner mapping for
baselines B–D are now implemented. The specification keeps
each input lineage distinct, uses the exact immutable checkpoint and deterministic
generation configuration, and fixes the message order to baseline input as `system` then
unchanged task as `user`. The sibling OpenAI-compatible adapter maps those messages while
preserving the existing response, evidence-slot, and sanitized-failure semantics without
widening `user_prompt_only`. ADR-0046 adds the shared additive contextual invocation result
and executor with the same closed output and failure judgments while retaining each B–D
source lineage. ADR-0047 implements separate canonical contextual attempts and runtime
observations, including complete task-keyed sets and unchanged API-observable evidence,
without widening user-prompt-only documents. ADR-0048 implements sequential B–D suite
execution through an explicit task-input preparation seam and returns one complete
observation set while owning no checkout or run identity. Shared contextual in-memory trace
construction and ADR-0049's three baseline-specific canonical trace documents are now
implemented. Their decoders retain exact accepted bytes and typed immutable input,
invocation, and runtime evidence without inventing loader paths or reconstructing live
preparation graphs. ADR-0050 now allocates schema version 4 as three additive immutable
document tables and fixes the byte-document storage seam without changing existing rows or
configuration. Migration 4, the three-table exact-byte SQLite adapter, application storage
coordination, packaging, and the existing diagnostic checks are implemented. Contextual
lookups decode into typed persisted evidence and never reconstruct operational loaders.
The other baselines are now locally CLI-runnable and their authenticated human judgments
can be stored. ADR-0053 and its implementation add baseline/run-owned score-only reports
and exact unreduced aggregations for those contextual judgments. A separate ordered
cross-baseline comparison consumes the unchanged `user_prompt_only` aggregation or one
contextual aggregation per source, supports the same run ID in distinct namespaces, and
requires the same complete suite, pinned checkpoint, task order/count, rubric order, and
exact denominators. Its report retains one accepted comparison without recalculation.
All four projections are read-only, add no schema beyond version 5, and never load or
display scorer provenance.
ADR-0051 now fixes the additive `benchmark run-contextual` interface, current-checkout
continuity, baseline-specific local options, existing exit-code mapping, and path-free
terminal projection. Its application coordinator, production B/C/D preparation bootstrap,
runner/storage composition, and CLI mapping are implemented without changing the legacy
command or configuration schema. ADR-0052 now fixes a separate baseline-aware
human-scoring-sheet identity for B-D. The editable document copies only task and
model-result evidence from the exact decoded contextual trace, while the complete accepted
sheet retains its authoritative trace document. Contextual submission is authenticated-only
and atomically stores completed bytes with baseline/run-owned immutable scorer provenance in
additive benchmark schema version 5. Existing user-prompt-only sheets, unattributed rows,
provenance, authentication, registry behavior, and CLI contracts remain unchanged.
The strict sheet codec and bounded stable-file loader, baseline-aware trace lookup,
schema-5 migration and atomic SQLite adapter, authenticate-before-load submission
coordinator, verified provenance lookup, bootstrap composition, and three additive CLI
commands are implemented. Success and failure projections omit operational paths, proof
material, rejected bytes, contextual input evidence, stored evidence, and exception text.
The additive `report-human-scores-contextual` and
`aggregate-human-scores-contextual` commands expose only exact score evidence for B-D.
`compare-human-scores-cross-baseline` and
`report-human-score-comparison-cross-baseline` accept ordered baseline/run coordinates,
reuse exit-code families 10 and 11, and fail closed without partial scores when source
evidence is not comparable. Existing `user_prompt_only` report, aggregation, comparison,
and comparison-report contracts and CLI output remain unchanged.
Empirical closure additionally requires authorized model runs,
an accepted real-work suite and pinned repository checkouts, the manual and SMC plans,
the tokenizer artifact, and configured serving infrastructure.

Proceed to execution features only if SMC shows:

- at least 30% reduction in irrelevant context
- zero mock/Storybook pattern leakage in benchmark set
- measurable improvement in selected-file precision
- lower human correction time in most tasks
- stable context generation across repeated runs

## 8. Failure interpretation

If model quality does not improve:

1. inspect retrieval precision
2. inspect context ordering
3. inspect conflicting rules
4. inspect pattern quality
5. only then question model capability

Do not hide retrieval failures behind prompt changes.
