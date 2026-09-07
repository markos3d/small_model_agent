# Small Model Context Runtime

This context describes the evidence and decisions used to build bounded,
repository-informed context for smaller coding models.

## Language

**Markdown budget response**:
The post-accounting determination that preserves an already within-budget result
or rejects an exceeds-budget result while retaining its exact evidence.
_Avoid_: Over-budget recovery, Markdown accounting

**Markdown budget exceeded failure**:
The terminal fail-closed response that retains one exact successful
exceeds-budget Markdown accounting result.
_Avoid_: Estimation failure, retry request, mutated accounting

**Independent JSON context representation**:
The machine-readable context projection rendered directly from the exact
aggregated context sections under its own versioned contract and evidence.
_Avoid_: Markdown serialization, Markdown fallback, shared format accounting

**Independent JSON full-packet accounting**:
The JSON-specific estimate and budget-fit evidence for one complete exact
independent JSON context representation.
_Avoid_: Markdown accounting, section-estimate sum, shared format accounting

**Benchmark suite run**:
One explicitly identified execution of every task in one benchmark suite under
one baseline; its run ID groups the task traces produced by that execution.
_Avoid_: Task attempt, task session, suite definition

**Task trace**:
The immutable evidence for one task attempt and its exact runtime observation
within one benchmark suite run, identified by run ID and task ID together.
_Avoid_: Runtime observation, suite trace, stored context packet

**Trace-set document store**:
The production SQLite persistence holding exactly one immutable canonical
trace-set JSON document per baseline and benchmark suite run ID.
_Avoid_: Relational trace decomposition, repository index, cache, session store

**Benchmark trace database**:
The separately versioned SQLite database whose own contiguous migration
lineage holds only immutable benchmark trace evidence.
_Avoid_: Repository index database, artifact index lineage, shared metadata store

**Invalid stored trace evidence**:
A stored trace-set document that no longer decodes canonically or that
decodes to a different suite run than the one it is stored under.
_Avoid_: Storage unavailability, absent trace set, repaired document

**Benchmark trace database diagnostics**:
The read-only `smc doctor` checks that inspect the benchmark trace database
against its own packaged migration lineage: path accessibility, fresh
initialization, and exact schema-version and expected-table discipline.
_Avoid_: Artifact index schema check, shared schema version, evidence repair

**User-prompt-only production runner**:
The OpenAI-compatible chat-completions adapter that satisfies the existing
runner port with exactly one non-streaming request per invocation against one
explicitly configured endpoint serving the immutable checkpoint.
_Avoid_: Model controller, orchestration loop, retrying client, streaming client

**Contextual baseline production runner**:
The additive OpenAI-compatible adapter that invokes one exact contextual baseline run
specification without widening or reinterpreting the user-prompt-only runner seam.
_Avoid_: Generalized legacy runner, user-prompt-only compatibility mode, model controller

**Contextual baseline invocation result**:
The shared additive success or sanitized failure of one B–D runner invocation, retaining
the exact contextual run specification and its distinct baseline preparation lineage.
_Avoid_: User-prompt-only result, baseline-erased response, runtime observation

**Contextual baseline runtime observation**:
The additive immutable binding of one B–D task attempt to its exact API-observable runtime,
elapsed-time, token-count, and termination evidence.
_Avoid_: User-prompt-only observation, invocation result, inferred runtime evidence

**Contextual baseline task-input preparation seam**:
The application interface through which suite orchestration obtains one already-authorized
B–D input preparation for the exact current task and pinned repository materialization.
_Avoid_: Checkout controller, inferred input provider, repository lifecycle

**Contextual trace-set evidence document**:
One of three baseline-specific canonical JSON documents retaining a complete B–D suite
run's accepted immutable input, invocation, and runtime evidence without operational paths.
_Avoid_: User-prompt-only trace set, optional baseline union, reconstructed live preparation

**Runner invocation evidence**:
The adapter-captured quartet of runtime, elapsed-time, token-count, and
termination evidence for the most recent runner invocation, taken exactly once
to construct its runtime observation.
_Avoid_: Runtime observation, task trace, port response, response payload

**Suite execution orchestration**:
The application coordination that drives every task of one benchmark suite
run sequentially through the closed preparation, run-specification,
execution, evidence-take, attempt, and observation contracts in canonical
order, then hands the completed observation set unchanged to trace-set
build-and-store under the explicit run ID.
_Avoid_: Model controller, retry loop, partial run, report generation

**Evidence-taking runner**:
The joint application capability of the unchanged runner port plus taking the
single-invocation evidence exactly once, satisfied structurally by the
production adapter without widening the runner port.
_Avoid_: Widened runner port, response payload, observation builder

**Broken task chain evidence**:
The closed fail-closed outcome of a suite task that cannot produce a
boundary-crossing attempt: the unchanged pass-through upstream failure, or
the closed suite-execution failure for missing or incompatible invocation
evidence, always stopping the suite before any later invocation.
_Avoid_: Invocation failure, partial trace set, skipped task, retry request

**Benchmark runner endpoint configuration**:
The workspace-configured frozen endpoint record — base URL, served-model
identifier, and request timeout — loaded from the `benchmark.runner`
configuration section and passed unchanged to the production runner.
_Avoid_: Weights identity, model checkpoint configuration, authentication
surface, CLI flag

**Benchmark run command**:
The CLI boundary that executes one complete benchmark suite run from an
explicit verbatim run ID, an explicit suite document path, and loaded
configuration, mapping every closed outcome onto sanitized output and a
closed exit code.
_Avoid_: Run-ID generator, database initializer, retry loop, report
generation

**Contextual benchmark run command**:
The additive CLI boundary that executes one complete suite under exactly one contextual
baseline using its explicit local authority while leaving the user-prompt-only command
unchanged.
_Avoid_: Baseline switch on benchmark run, checkout manager, empirical comparison

**Benchmark run precondition failure**:
The closed fail-closed refusal, before any model work, of a benchmark run
whose configured benchmark trace database file does not exist; the
corrective action is `smc init`.
_Avoid_: Storage unavailability, schema diagnostics, lazy database creation

**Completed human scoring sheet**:
One canonical human scoring sheet whose six rubric values for every stored task
trace are strict integers from 0 through 4 and whose copied evidence matches that
immutable trace set exactly.
_Avoid_: Draft scoring sheet, automated retrieval score, benchmark report

**Human scoring sheet ingestion**:
The read-only acceptance of one completed human scoring sheet after exact document,
task-binding, stored-evidence, and score-completion verification.
_Avoid_: Score persistence, scorer authentication, aggregation, report generation

**Stored completed human scoring sheet**:
The one immutable accepted completed human scoring-sheet document owned by a stored
benchmark suite run ID and retained as its exact canonical submitted bytes.
_Avoid_: Draft scoring sheet, trace-set mutation, decomposed rubric record, automated retrieval score

**Invalid stored human scoring evidence**:
A persisted completed scoring-sheet document that cannot be re-ingested against its
owning immutable stored trace set or whose stored run identity disagrees with that owner.
_Avoid_: Missing scoring sheet, storage unavailability, corrected document

**Human-only scoring report**:
The deterministic read-only presentation of the six exact persisted human rubric scores
for every task in one explicitly identified completed scoring sheet, without aggregates
or automated retrieval evidence.
_Avoid_: Human-score aggregation, automated benchmark report, scoring sheet

**Human-score aggregation**:
The deterministic read-only suite-level evidence derived from one persisted completed
human scoring sheet as six ordered per-rubric and one cross-rubric exact unreduced
earned-score/possible-score pairs.
_Avoid_: Human-only scoring report, average, percentage, grade, automated retrieval aggregation

**Human-score comparison**:
The deterministic read-only exact difference between ordered reference and candidate
human-score aggregations for two distinct runs over the same complete benchmark suite.
_Avoid_: Human-only scoring report, ranking, pass/fail judgment, statistical significance, automated retrieval comparison

**Human-score comparison report**:
The versioned deterministic presentation of one accepted exact human-score comparison,
retaining its ordered roles, complete-suite comparability, exact source ratios, and
signed differences without recalculation or automated retrieval evidence.
_Avoid_: Human-only scoring report, comparison calculation, combined benchmark report,
ranking, pass/fail judgment

**Authenticated human-scorer principal**:
The issuer-scoped principal established by successful trusted local proof verification
before one authenticated completed-sheet submission.
_Avoid_: Human scorer identity, CLI label, operating-system account, proof file

**Scorer-created authentication proof**:
A high-entropy opaque bearer secret created and custodied outside SMC by the human scorer;
its unique registry digest match establishes one authenticated human-scorer principal.
_Avoid_: SMC-generated credential, scorer identity, principal identifier, benchmark evidence

**Local human-scorer authentication registry**:
The operator-custodied local trust source that declares one issuer namespace and maps
principal identifiers to proof digests for offline authentication.
_Avoid_: Scorer database, identity provider, credential file, benchmark evidence

**Human-scorer registry initialization**:
The one-time creation of a new local human-scorer authentication registry containing
exactly one issuer and one principal derived from a scorer-created proof.
_Avoid_: Registry administration, principal addition, registry repair, credential rotation

**Human-scorer registry initializer**:
The SMC boundary that creates only an absent one-issuer, one-principal local registry
without generating, returning, or retaining the scorer-created proof.
_Avoid_: Proof generator, registry editor, identity provider, credential recovery service

**Existing-registry refusal**:
The closed result when registry initialization encounters any existing entry at the
configured destination and leaves it unchanged without inspection or repair.
_Avoid_: Registry conflict resolution, migration, replacement, validation

**Human scorer identity**:
The canonical durable issuer-and-principal representation derived only from one
authenticated human-scorer principal.
_Avoid_: Authenticated principal evidence, display name, proof digest, scorer profile

**Human scorer provenance**:
The immutable run-owned binding stating which human scorer identity is responsible for
the complete accepted scoring sheet and all six rubric judgments for every task.
_Avoid_: Scoring-sheet field, authentication proof, mutable attribution, scorer profile

**Contextual human scoring sheet**:
The editable baseline-aware projection of one immutable B-D contextual trace document,
containing task and model-result evidence plus six rubric fields but no contextual input
or runtime evidence.
_Avoid_: User-prompt-only scoring sheet, contextual trace document, context export

**Contextual completed human scoring sheet**:
One fully scored contextual sheet owned immutably by `(baseline_identity, run_id)` and
retaining its exact submitted bytes and authoritative decoded trace document.
_Avoid_: User-prompt-only completed sheet, draft sheet, post-hoc attribution

**Contextual human-only scoring report**:
The deterministic score-only presentation of one contextual completed sheet identified
by its baseline namespace and run ID.
_Avoid_: Contextual scoring sheet, scorer provenance report, aggregate report

**Contextual human-score aggregation**:
The exact six-rubric and cross-rubric earned/possible evidence derived from one contextual
completed sheet identified by its baseline namespace and run ID.
_Avoid_: User-prompt-only aggregation, percentage, grade, scorer attribution

**Cross-baseline human-score source**:
One human-score aggregation identified by the ordered pair of baseline namespace and run
ID; equal run IDs in different baseline namespaces identify different sources.
_Avoid_: Run ID alone, scoring sheet, baseline-erased aggregation

**Cross-baseline human-score comparison**:
The exact candidate-minus-reference difference between aggregations from two distinct
baseline namespaces over the same complete benchmark suite and rubric scope.
_Avoid_: Same-baseline comparison, ranking, winner, statistical significance

**Contextual human scorer provenance**:
The immutable baseline-and-run-owned binding created atomically with one contextual
completed sheet from an authenticated human scorer identity.
_Avoid_: User-prompt-only provenance, authentication proof, mutable attribution

**Authenticated completed human scoring-sheet submission**:
The operation that first authenticates one human scorer and then accepts a completed
sheet only when that sheet and its human scorer provenance can be created together.
_Avoid_: Legacy completed-sheet submission, post-hoc attribution, partial success

**Human scorer provenance report**:
The separate versioned read-only projection of one run's immutable human scorer
provenance, independent of scoring-sheet and human-score reports.
_Avoid_: Human-score report, scorer profile, credential report, combined benchmark report

**Unattributed completed human scoring sheet**:
An accepted completed sheet with no atomically created human scorer provenance binding.
_Avoid_: Anonymous scorer identity, missing score evidence, attachable provenance

**Phase 5 local benchmark readiness**:
The deterministic local capability to create, retain, authenticate, and report canonical
benchmark evidence for the accepted baseline boundaries without claiming empirical value.
_Avoid_: Phase 5 completion, benchmark success, model-quality proof

**Phase 5 empirical completion gate**:
The evidence checkpoint requiring comparable real-work results from all four documented
baselines before SMC may claim Phase 5 value or general readiness for autonomous coding.
Experimental disabled-by-default execution development is permitted by ADR-0054.
_Avoid_: Local test gate, contract completeness, single-baseline readiness

**Static AGENTS.md baseline input**:
The exact bounded UTF-8 content of the repository-root `AGENTS.md` at a benchmark task's
pinned revision, paired with the unchanged task prompt.
_Avoid_: Nested instruction discovery, empty user-prompt fallback, expected-evidence scope

**Manual file selection manifest**:
The canonical caller-owned document in which a human benchmark curator binds an ordered,
non-empty file selection to every task and repository revision in one benchmark suite.
_Avoid_: Benchmark ground truth, inferred selection, mutable curator profile

**SMC context baseline input**:
The exact within-budget canonical Phase 4 JSON rendering for the same benchmark task and
pinned repository revision, retained with its complete accounting lineage.
_Avoid_: Stored context packet, re-rendered JSON, user-prompt-only compatibility mode

**SMC context baseline plan**:
The canonical caller-owned document that binds every suite task to the explicit inputs
needed to reproduce its SMC context baseline without consulting expected evidence.
_Avoid_: Runtime configuration, stored context packet, inferred context parameters

**Controlled patch**:
A bounded proposal over operator-selected existing Git files, bound to repository identity,
HEAD, exact original and replacement contents, and host-computed digests.
_Avoid_: Approved change, arbitrary shell command, generated benchmark evidence

**Patch recovery journal**:
A retained runtime session containing the exact bytes and state needed to restore a
controlled patch after partial application or verification failure. Active recovery
evidence is exempt from normal session expiry.
_Avoid_: Git commit, temporary diff, canonical benchmark trace

**Patch finalization**:
The explicit acceptance of an applied patch that releases recovery retention without
creating a Git commit or establishing semantic correctness.
_Avoid_: Automatic approval, verified model quality, rollback
