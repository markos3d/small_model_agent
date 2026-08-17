# Fixture expectations

`phase5-benchmark-task-v1.json` records the initial immutable benchmark-task
contract: stable format identity, task identity and category, repository
version, exact prompt, required repository artifacts, forbidden artifact
ground truth, and required knowledge and approved-pattern identities. It does
not define task-file encoding, loading, trace storage, runners, reports, CLI
behavior, model invocation, or any context-rendering lineage.

`phase5-benchmark-retrieval-scoring-v1.json` records the immutable explicit
retrieval-observation identity and deterministic scorer identity, plus the
exact numerator and denominator identity sets and integer counts for
selected-file precision and recall, forbidden artifact inclusion, required
knowledge inclusion, and approved-pattern inclusion. It references the task
fixture without adding loading, suite, persistence, runner, report, CLI, model,
context-token, or context-rendering behavior.

`phase5-benchmark-suite-v1.json` records the immutable deterministic in-memory
suite contract over explicitly supplied benchmark tasks: stable suite identity,
non-empty unique membership, canonical task-ID order, and unchanged task,
repository-pin, and expected-evidence values. It is an acceptance oracle, not a
task-file encoding or loader, and adds no discovery, persistence, runner, score
aggregation, report, CLI, model, context-token, runtime-observation, or
context-rendering behavior.

`phase5-benchmark-suite-json-v1.json` is the byte-exact canonical Phase 5 suite
document oracle. It records declared suite, task, and expected-evidence field
order, canonical collection order, compact ASCII-escaped JSON, UTF-8 encoding,
and exactly one terminal LF. It is also the success oracle for the pure
in-memory decoder, which preserves those exact bytes and returns a validated
suite without adding loading, discovery, persistence, runner, report, CLI,
model, evaluation, runtime observation, or context-rendering behavior.
It is also the unchanged success oracle for the explicit-path read-only
filesystem loader, which retains the complete decoder result without adding
repository-relative identity, scanning, discovery, or persistence.

`phase5-benchmark-task-preparation-v1.json` records the stable projection of
the immutable deterministic preparation of exactly one explicitly selected
loaded task for one existing baseline identity. The result retains the loader,
exact bytes, decoder, suite, selected task, repository pin, and expected
evidence unchanged; the machine-specific absolute source path remains in that
nested source rather than being duplicated in this fixture projection. It adds
no execution, runner configuration, observation, persistence, trace, report,
CLI, model, context, or rendering behavior.

`phase5-user-prompt-only-baseline-input-preparation-v1.json` records the stable
projection of exactly one immutable deterministic input prepared from a
successful `user_prompt_only` task preparation. Its only baseline input is the
selected task's exact prompt, while the result retains the complete preparation,
loader-byte, decoder, suite, task, repository-pin, expected-evidence, and
baseline-identity source chain unchanged. It adds no system prompt, repository
content, context, runner configuration, execution, persistence, or rendering.

`phase5-user-prompt-only-run-specification-v1.json` records the stable public
shape of one successful deterministic run specification prepared from that
baseline input. It pins the exact Qwen3.5-27B weights revision, greedy generation
with its output bound and thinking mode, explicit system-prompt absence, and one
unchanged user message. It executes no model and adds no adapter, runtime,
observation, persistence, trace, report, CLI, or context behavior.

`phase5-user-prompt-only-invocation-result-v1.json` records the stable public
shape of one successful invocation result produced through the adapter-neutral
runner seam and a deterministic in-memory test double. The result retains the
exact canonical run specification and its complete preparation chain by
identity while exposing only the exact raw generated text. It records no
runtime observation and adds no production adapter, model, weights, transport,
persistence, trace, report, CLI, or context behavior.

`phase5-user-prompt-only-execution-attempt-set-v1.json` records the stable
projection of one already-created boundary-crossing success or sanitized
failure per task of one explicitly supplied suite. It uses task identity as
the version 1 attempt key, follows canonical suite order, preserves complete
source chains by identity, and pins the exact Qwen3.8 weights revision. It
performs no invocation and records no runtime identity, elapsed time, token
counts, stop reasons, persistence, trace, report, CLI, or context behavior.

`phase5-user-prompt-only-runtime-observation-v1.json` records the stable
projection of explicit OpenAI-compatible runtime evidence for one unchanged
already-created successful execution attempt. It covers the API-reported vLLM
version and complete system fingerprint, monotonic caller-observed integer
milliseconds, internally consistent API usage counts with unavailable tokenizer
identity, `length` termination with null additional stop detail, and the exact
Qwen3.8 weights revision retained through the source attempt. The contract also
supports closed unavailable evidence for sanitized failures, but adds no runner,
clock, tokenization, filesystem, model, persistence, trace, report, CLI, or
suite-level observation behavior.

`phase5-user-prompt-only-runtime-observation-set-v1.json` records the stable
projection of exactly one unchanged runtime observation per attempt in one
already-created canonical user-prompt-only execution-attempt set. Task keys are
derived from preserved source attempts, output follows canonical attempt-set
order, and both successful and sanitized failed evidence are represented. The
complete supplied set, attempts, observations, and nested evidence remain
identity-preserved. It adds no runner, timing, tokenization, filesystem or model
access, aggregation, persistence, trace storage, report, CLI, or context
behavior.

`phase5-benchmark-observation-set-v1.json` records the immutable deterministic
in-memory retrieval-observation-set contract for one explicitly supplied suite.
It binds exactly one unchanged `BenchmarkRetrievalObservation` to every suite
task ID, rejects duplicate, missing, and unknown task IDs, follows canonical
suite task order, and preserves the complete suite, tasks, repository pins, and
expected evidence unchanged. It adds no scoring, aggregation, loading,
discovery, persistence, runner, report, CLI, model, context-token,
runtime-observation, or context-rendering behavior.

`phase5-benchmark-retrieval-score-set-v1.json` records the deterministic
task-keyed application of the exact retrieval scorer to the complete
observation set while preserving all source evidence unchanged.

`phase5-benchmark-retrieval-micro-aggregation-v1.json` records the exact
suite-level sums of every task numerator and denominator for all five retrieval
metrics. Task-level `0/0` evidence contributes `+0/+0`; the complete source
score set retains every task-level identity and count record unchanged. The
fixture adds no floating-point value, macro average, threshold, loading,
persistence, runner, report, CLI, model, runtime, or rendering behavior.

`phase1-acceptance-v1.json` is the versioned, stable acceptance contract for
representative artifact classifications, production-pattern eligibility,
Angular and Spring relationships, and partial-parser warnings. Dynamic scan
identity and timestamps remain runtime metadata and are intentionally excluded
from this fixture contract.

`phase2-knowledge-loading-v1.json` and `phase2-pattern-loading-v1.json` record
the deterministic order and normalized source-path contracts for the Phase 2
read-only loaders.

`phase2-pattern-proposal-v1.json` records the stable portion of the deterministic
read-only pattern proposal preview. Runtime scan and Git commit identities, plus
the equivalent rendered YAML string, are intentionally excluded.

`phase3-task-classification-v1.json` records the complete deterministic,
rule-first task-classification result for the primary filtering example,
including stable reason codes and canonical explanation ordering.

`phase3-lexical-candidate-generation-v1.json` records deterministic lexical
candidate identity, repository-artifact provenance, explicit token evidence,
canonical candidate and reason ordering, and the pre-filter inclusion of an
unsafe artifact for the primary filtering example.

`phase3-repository-candidate-hard-filtering-v1.json` records the deterministic
included and excluded decisions over that candidate set, including retained
lexical evidence and closed pre-scoring safety reason codes.

`phase3-repository-candidate-lexical-scoring-v1.json` records deterministic
integer lexical components and totals for included filter decisions, plus the
visible unscored disposition of an excluded high-match candidate.

`phase3-repository-candidate-lexical-ranking-v1.json` records descending lexical
rank for scored included candidates, the canonical candidate-key tie-breaker,
and the visible unranked disposition of an excluded candidate.

`phase3-repository-candidate-retrieval-trace-v1.json` records the canonical
five-stage explanation over the complete classification, candidate-generation,
hard-filter, lexical-score, and lexical-rank chain without making a new
retrieval decision.

`phase3-repository-candidate-retrieval-explanation-v1.json` records the
deterministic output projection over that complete trace: explicit overall
outcome, canonical stage explanations, ranked included candidates, and visible
excluded candidates with their evidence and decisions intact.

`phase3-repository-candidate-retrieval-failure-v1.json` records the closed
failure and reason codes, deterministic failed-stage explanations, and safe
canonical candidate identity and project-relative path evidence. Its `failed`
outcome is distinct from valid empty-index and no-match explanation outcomes.

`phase3-repository-candidate-retrieval-flow-v1.json` records the explicit
success-or-failure boundary of the deterministic in-memory coordinator,
including matches, valid empty-index and no-match successes, invalid task
input, duplicate indexed identity evidence, canonical stage outcomes, ranked
inclusions, and visible exclusions.

`phase3-repository-candidate-selection-v1.json` records deterministic bounded
selection over coordinator results: exact lexical-rank prefixes under explicit
positive maxima, complete selected rank evidence, unchanged visible
hard-filter exclusions, successful empty-index and no-match selections, and
unchanged existing failure output.

`phase3-repository-context-input-planning-v1.json` records the deterministic
metadata-only projection over ranked-candidate selections: selected lexical
rank order, existing candidate identities, complete indexed provenance,
original ranks and inclusion reasons, unchanged visible hard-filter
exclusions, successful empty-index and no-match plans, and unchanged existing
failure output.

`phase3-repository-context-input-loading-v1.json` records deterministic
read-only UTF-8 content loading over successful metadata-only plans: exact
planned order and metadata, complete file contents, unchanged visible
hard-filter exclusions, successful empty outcomes, unchanged retrieval
failures, and a closed missing-input failure.

`phase3-repository-context-input-token-estimation-v1.json` records deterministic
read-only estimation over successful loaded repository inputs: the versioned
UTF-8-byte estimator identity, exact loaded order, content and metadata,
one-based order evidence, non-negative estimates, unchanged visible hard-filter
exclusions, successful empty outcomes, and unchanged retrieval and loading
failures.

`phase3-repository-context-input-token-accounting-v1.json` records deterministic
read-only total accounting over successful estimated repository inputs: the
strict positive maximum, exact estimate sum, closed within-budget or
exceeds-budget outcome, exact remaining or excess tokens, every estimated input
and hard-filter exclusion unchanged, successful zero-total empty outcomes, and
unchanged retrieval, loading, and token-estimation failures.

`phase3-repository-context-input-budget-selection-v1.json` records deterministic
whole-input selection over successful accounting: all-input admission within
budget, the longest fitting lexical-order prefix over budget, complete
unchanged suffix exclusions, the first-input-exceeds boundary, exact admitted,
excluded, and remaining totals, unchanged hard-filter exclusions, successful
empty outcomes, and unchanged retrieval, loading, and token-estimation
failures.

`phase3-repository-context-input-pipeline-v1.json` records the deterministic
application coordinator over the completed repository context-input slices:
explicit candidate and context maxima, unchanged lexical order and exclusions,
complete successful source continuity, successful empty outcomes with the full
maximum remaining, and unchanged retrieval, loading, and estimation failure
boundaries.

`phase3-repository-context-input-use-case-v1.json` records the deterministic
end-to-end application boundary from explicit task text, indexed artifacts,
known feature modules, candidate and context maxima, and the existing content
and estimation ports through lexical retrieval and the completed context-input
pipeline. It covers complete successful source continuity, unchanged lexical
and exclusion order, full-budget empty outcomes, and unchanged retrieval,
loading, and estimation failure boundaries.

`phase4-context-section-budget-allocation-v1.json` records the initial
versioned context-builder allocation contract: the complete model maximum,
explicit model-output reserve, derived context maximum, canonical section
identities and weights, exact percentage floors, deterministic
largest-remainder evidence, and exact section and full-window accounting.

`phase4-repository-evidence-section-budget-handoff-v1.json` records the
deterministic handoff from that full allocation to existing repository-input
accounting and whole-input prefix selection. It distinguishes the full model
window, total context maximum, and canonical repository-evidence capacity while
preserving complete source content and explicit non-admitted suffix evidence.

`phase4-repository-evidence-representation-planning-v1.json` records the first
versioned representation-planning contract over that handoff. It projects only
already-admitted inputs into immutable `full_file` metadata, preserves exact
content and estimates, and distinguishes planned representation totals and
remaining repository capacity from the full model and total context maxima.

`phase4-repository-evidence-file-excerpting-v1.json` records the initial
versioned file-excerpting contract over that complete representation plan. It
maps every planned full file to one immutable one-based line range, preserves
content, metadata, order, estimator and token evidence, retains excluded suffix
evidence, and distinguishes planned, excerpt, remaining, section, context, and
model-window accounting.

`phase4-repository-evidence-section-serialization-v1.json` records the initial
versioned serialization contract over that complete excerpt plan. It projects
each excerpt into one canonical immutable repository-evidence section item with
exact path, inclusion reason, inclusive line range, content, lexical and stage
orders, estimator identity, and token estimate. The complete source plan,
excluded suffix, all capacities and totals, remaining capacity, and upstream
failure objects remain unchanged.

`phase4-repository-warnings-section-planning-v1.json` records the initial
versioned warnings-section planning contract over that complete serialized
repository-evidence section. It projects only preserved hard-filter exclusions
into canonical warning order with exact candidate identity, project-relative
path and provenance, closed exclusion reasons, and source evidence order.
Budget-only suffix exclusions remain separately visible and are not warnings.

`phase4-repository-warnings-section-serialization-v1.json` records the initial
versioned structured warnings serialization contract over that complete plan.
It projects every planned warning one-to-one in existing warning order into an
immutable canonical section item, preserving exact source warning evidence,
identity, project-relative path and provenance, closed reasons, evidence,
warning, and section order. The complete nested repository-evidence source and
budget-only suffix exclusions remain unchanged.

`phase4-output-contract-section-planning-v1.json` records the initial versioned
context-only output-contract planning boundary over that complete serialized
warnings section. It keeps required response elements distinct from
prohibitions, represents both as closed identities in documented order, and
preserves the entire nested source and budget-only suffix evidence unchanged.

`phase4-output-contract-section-serialization-v1.json` records the initial
versioned structured output-contract serialization boundary over that complete
plan. It maps every required response element and prohibition one-to-one into
separate immutable item types in canonical order, preserving exact source
directives, identities, directive and section order, the entire nested warnings
and repository-evidence chain, budget-only suffix evidence, and failures.

`phase4-context-serialization-v1.json` records the initial versioned canonical
context boundary over that complete serialized output-contract section. It
preserves the entire source object and therefore every nested structured
directive, warning, repository-evidence item, decision, exclusion, content,
line, estimator, estimate, total, remaining-capacity, and failure value without
introducing a human rendering or constructing unrelated context sections.

`phase4-context-task-section-planning-v1.json` records the initial versioned
task-section plan over that canonical structured context. It preserves the
explicit task text, exact existing task classification, complete source
context, and canonical task-section identity without interpretation or
reclassification.

`phase4-context-task-section-serialization-v1.json` records the adjacent
canonical structured task-section serialization. It preserves the complete
plan, task text, classification, source context, and contract identities
without rendering, token policy, packet mutation, persistence, or CLI behavior.

`phase4-context-mandatory-rules-section-planning-v1.json` records the initial
versioned mandatory-rules planning contract over that serialized task section
and a complete validated knowledge inventory. It selects active mandatory
items using conservative conjunctive classified-task scope matching and the
existing precedence order, while preserving the complete inventory and task
section without date evaluation, conflict resolution, token policy,
serialization, assembly, persistence, rendering, or CLI behavior.

`phase4-context-mandatory-rules-section-serialization-v1.json` records the
adjacent canonical structured mandatory-rules serialization. It maps each
selected knowledge item one-to-one and in plan order while preserving the
complete plan, inventory, task section, metadata, content, provenance, and
validity values without token policy, date evaluation, conflict resolution,
assembly, rendering, persistence, or CLI behavior.

`phase4-context-architecture-constraints-section-planning-v1.json` records the
initial versioned architecture-constraints planner over the complete serialized
mandatory-rules section. It selects only active scoped architecture decisions
in existing precedence order, exposes IDs omitted because the mandatory-rules
section already owns them, and preserves the complete inventory and source
chain without fallback selection, date evaluation, conflict resolution, token
policy, serialization, assembly, rendering, persistence, or CLI behavior.

`phase4-context-architecture-constraints-section-serialization-v1.json`
records the adjacent canonical structured architecture-constraints
serialization. It maps each selected decision one-to-one and in plan order,
preserves the exact mandatory-rule exclusion IDs and complete source chain, and
adds no selection, content, date, conflict, token, approved-pattern, assembly,
rendering, persistence, model, or CLI semantics.

`phase4-context-approved-patterns-section-planning-v1.json` records the first
approved-pattern planner over the complete serialized architecture section and
validated pattern inventory. Explicit task intents use exact symbolic overlap;
every pattern stack requirement must match an explicitly supplied numeric
project version. It preserves all inventory entries and records canonical
selection or exclusion evidence without loading pattern source files,
serializing a pattern section, estimating tokens, assembling a packet,
rendering, persisting, invoking a model, or registering CLI behavior.

`phase4-context-approved-patterns-section-serialization-v1.json` records the
adjacent canonical structured approved-pattern serialization. It maps each
selected pattern one-to-one and in plan order, preserves the exact source
pattern and selection decision, exposes every existing pattern field unchanged
plus one-based section order, and treats exact approved status as the only
approval evidence. The complete plan, inventory, architecture section, and
nested source chain remain unchanged without loading source-file content or
adding rationale, date, token, assembly, rendering, persistence, model, or CLI
semantics.

`phase4-context-explanation-v1.json` records the initial versioned canonical
explanation boundary over that exact serialized context. It preserves the
complete source object and its nested decisions, evidence, directives,
exclusions, and accounting without inventing explanation prose or a duplicate
projection.

`phase4-stored-context-packet-v1.json` records the initial versioned canonical
storable payload boundary over that exact context explanation. It preserves the
complete explanation and nested chain without adding persistence identifiers,
timestamps, lifecycle state, storage fields, rendering, or database behavior.

`phase5-user-prompt-only-trace-v1.json` records one immutable task trace within
an explicitly identified benchmark suite run. It projects the `(run_id,
task_id)` key and source-derived suite, baseline, repository revision, attempt,
and observation identities while the contract preserves the exact supplied
attempt, observation, and complete nested evidence by object identity.

`phase5-user-prompt-only-trace-set-v1.json` records the immutable task-keyed
trace set for one complete benchmark suite run. It projects the shared run ID,
suite ID, canonical task order, per-task trace keys, attempt outcomes, and exact
trace-to-observation identity continuity without aggregation or persistence.

`phase5-user-prompt-only-trace-storage-v1.json` records the persistence-neutral
create/read seam over one complete trace set. It projects closed stored/found
outcomes, run and task identity, and exact object preservation without choosing
a database, schema, timestamp, lifecycle, replacement, retry, or CLI policy.

`phase5-user-prompt-only-trace-set-json-v1.json` records the canonical
deterministic version 1 JSON document for one complete trace set. It projects
the document identity, media type, encoding, and the exact parsed document —
run ID, the embedded canonical suite serialized once, and per-task free
evidence (source path, closed invocation outcome, and the four
runtime-observation evidence unions) in canonical suite order — with the
machine-specific absolute source path replaced by a stable placeholder. All
other chain values remain fixed by the closed version 1 contracts and are not
repeated in the document.

`phase5-user-prompt-only-trace-set-json-decoding-v1.json` records the
fail-closed decoder over those exact canonical bytes. It projects the decoder
identity, the successful decoding of one value-equal connected trace set whose
reconstructed chains share one suite object and satisfy the existing identity
validators, exact input-byte preservation, and the closed noncanonical-document
failure carrying the exact canonical replacement bytes.

`phase5-user-prompt-only-human-scoring-sheet-json-v1.json` records the exact
pretty-printed editable JSON projection of one stored `user_prompt_only` trace
set. It binds six blank 0-through-4 rubric slots to every `(run_id, task_id)`
trace identity and projects only the suite, pinned checkpoint, task ground
truth, and exact invocation result needed for review, without runtime,
filesystem, storage, automated retrieval-score, reviewer, timestamp, or report
evidence.
