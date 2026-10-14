# 11 — Implementation Roadmap

## Consolidated status — 2026-10-13

The agreed scoped implementation is complete. The [final handoff](53-implementation-closeout-20261013.md)
records 1,991 passing tests, 15 Windows skips, real planning/session checks, isolated live
patch generation/apply/verification/exact rollback, automatic rollback on test failure, and
an imported wheel verified against every current Python module and SQL migration.
[Current implementation status](16-remaining-implementation.md) separates human acceptance
and explicitly deferred extensions. Earlier slice counts below are historical evidence.

Latest [claim-check reliability work](52-claim-assessment-repair-20261013.md) adds one bounded
assessment repair and rationale-first grading. Full checks pass 1,989 tests, with 15 Windows
skips. Small diagnostic calibrations improve to 8/8 and 4/4; semantic acceptance stays open.

Latest [planning improvements, 2026-10-13](51-planning-improvements-20261013.md): exact
declaration completion, optional support checks, configured profiles and bounded retries.
Current full checks pass 1,984 tests with 15 Windows skips. Semantic/human acceptance remains open.

## Current completion status (2026-10-12)

The [agent-run user testing](50-agent-run-user-testing-20261012.md) exercises four real CLI
journeys and fixes blank/padded task input in the bootstrap. A fifth live invocation and
six boundary cases confirm the fix. Latest checks pass 1,959 tests with 15 Windows skips;
model content remains unverified and the earlier testing ZIPs remain snapshots.

The [autonomous quality work](48-autonomous-quality-20261012.md) binds generated citations to
actual supplied lines, blocks implementation while evidence gaps remain, and supports CSS
follow-up identifiers. The latest complete checks pass 1,955 tests and 15 Windows skips;
192 canonical preparations remain unchanged. The tested internal-server profile uses 64k
caller context with lexical excerpts; parser selection remains optional.
The [current user testing guide](49-quality-user-testing-20261012.md) accompanies 24 valid
final-profile records (23 initial plus one explicit retry), all blocked for missing evidence.
This is controlled read-only testing readiness, with 32/36 expected paths, not semantic acceptance.

The [cited-context correction](47-balanced-followup-evidence-20261012.md) prevents a
broad follow-up search from automatically replacing nearly all original context. Remaining
original files cited by the validated proposal receive priority alongside new sources.
The broader balanced candidate is rejected; the retained implementation prioritizes citations.
Full checks pass 1,942 tests and 15 Windows skips, with 192 unchanged canonical preparations.
This does not close semantic or human acceptance.

The [parser-backed excerpt experiment](46-source-excerpt-experiments-20261012.md) is available
through explicit configuration. Existing lexical compaction remains the default; the experiment
improves some body coverage but does not establish semantic acceptance.

Phases 0–4 and the scoped implementations of phases 6–8 are delivered. The detailed
slice history below includes earlier boundaries; use
[remaining implementation](16-remaining-implementation.md) for current runtime scope.
Phase 5 remains open for empirical acceptance, including attributable human review;
passing code checks alone cannot close it. Phase 9 is optional and remains deferred.

The autonomous evaluation now includes a [complete canonical AI review](43-canonical-ai-review-20261012.md)
and [complete 24-task live semantic review](44-live-semantic-review-20261012.md), with source-bound
rationales and preserved missing/invalid results. Consolidated recommendations and commands are
in the [user testing package](45-user-testing-package-20261012.md); human scoring remains separate.

The latest implementation closes the outdated Phase 1-only provider diagnostics:
`smc doctor` now reports effective LLM, semantic retrieval, MCP and execution
configuration, including actionable warnings for unused services and missing patch
verification commands. These checks are offline, not service health probes.

The [October 10 live planning validation](38-live-planning-validation-20261010.md)
also verifies bounded excerpt compaction, short technical follow-up identifiers,
evidence-gap coverage and three schema/citation-valid live CLI plans with durable
session round trips. Human empirical acceptance remains outstanding.

The [final implementation audit](39-implementation-completion-20261010.md) verifies
all 24 tasks through production token budgeting: 35/36 required path occurrences remain,
with no loss of retrieved required evidence. One transient tokenizer failure and its
separate successful retry are retained. The scoped technical implementation is complete.

## Phase 0 — Repository and test harness

Deliverables:

- Python project skeleton
- CLI framework
- configuration schema
- logging
- unit test setup
- sample fixture repository
- architecture tests for dependency boundaries

Exit criteria:

- `smc --help`
- `smc init`
- tests run locally

## Phase 1 — Repository Intelligence

Deliverables:

- scanner
- ignore rules
- stack detection
- artifact model
- role classification
- initial Angular and Spring parser adapters
- JSON manifest export
- incremental fingerprints

Commands:

```bash
smc analyze
smc doctor
```

Exit criteria:

- target repository scans successfully
- mock, test, Storybook, generated, and production roles are distinguishable
- component/template/style links work
- controller/service relationships work for common cases

## Phase 2 — Knowledge and Pattern Library

Deliverables:

- YAML front matter loader
- knowledge validation
- conflict priority
- pattern metadata
- pattern proposal command
- anti-pattern representation

Commands:

```bash
smc knowledge list
smc knowledge validate
smc patterns list
smc patterns propose
smc patterns validate
```

The initial `smc patterns propose` delivery is a deterministic read-only
candidate preview. Candidate writing and approval remain separate future
workflow decisions.

Exit criteria:

- company/project/stack rules load
- the complete validated knowledge inventory is queryable
- the complete validated pattern inventory is queryable
- forbidden and deprecated patterns are excluded by default

## Phase 3 — Retrieval Engine

Deliverables:

- task classifier
- lexical candidate generator
- embedding candidate generator
- graph candidate generator
- hard filters
- hybrid score
- reranker integration
- explanation output

The initial task-classifier, lexical candidate-generation, repository-artifact
hard-filtering, lexical-scoring, lexical-ranking, retrieval-trace,
retrieval-explanation output, retrieval-failure output, in-memory retrieval-flow
coordinator, ranked-candidate selection, and metadata-only repository
context-input planning, repository context-input content-loading, and repository
context-input token-estimation, repository context-input total-accounting,
whole-input budget selection, and their narrow application coordinator are
complete as deterministic domain and application contracts.
Classification covers stack, intent, artifact target, feature module, and risk. Lexical
generation consumes already indexed artifacts and emits adapter-independent
identity, provenance, and exact token evidence. Hard filtering gives every
generated candidate an explicit included or excluded decision before scoring,
preserves unsafe high-match evidence, and permits only production artifacts
plus explicitly targeted migrations. Lexical scoring assigns fixed integer
points to the recorded evidence of included candidates while excluded
candidates remain visible and unscored. Lexical ranking orders only those
scored inclusions by descending total with a canonical candidate-key
tie-breaker; excluded candidates remain visible and unranked. The in-memory
trace preserves all five results, validates their continuity, and explains
their canonical stages and explicit source outcomes without making a new
decision. The output projection retains that complete trace while exposing its
outcome, stages, ranked inclusions, and visible exclusions under closed codes
and canonical ordering. The separate failure projection distinguishes `failed`
from valid empty-index and no-match outcomes and exposes only closed diagnostics
plus normalized project-relative evidence. Hybrid signals, diversity,
reranking, trace and failure persistence, retrieval orchestration beyond the
completed bounded lexical selection, and context construction beyond ordered
full-content inputs with immutable total and budget-fit evidence remain future
work. Selection preserves an
explicit maximum-length lexical-rank prefix, all hard-filter exclusions, valid
empty outcomes, and existing failures without adding another retrieval signal.
The context-input planner projects that selection to ordered existing identity,
complete provenance, rank, and inclusion-reason metadata while preserving
exclusions, empty outcomes, and failures. The content loader resolves only
those planned repository-relative paths through an application port, preserves
the plan exactly, and returns complete UTF-8 text or closed path and file
failures without partial success. It does not budget tokens, select excerpts or
representations, or render context. The token-estimation service preserves that
complete loaded result and uses an explicit port with a versioned
`ceil(UTF-8 byte length / 4)` adapter contract. It validates estimator identity,
candidate identity, path, order, content, and strict non-negative integer
estimates, while preserving empty outcomes and passing upstream failures through
unchanged. It does not allocate budgets, truncate or select content, or render
context.

The total-accounting service accepts one strict positive maximum, preserves the
complete estimated result, sums only its existing non-negative estimates, and
reports closed within-budget or exceeds-budget evidence with exact remaining or
excess tokens. It preserves empty outcomes and passes all upstream failures
through unchanged. It does not allocate section budgets, truncate or omit
inputs, select excerpts or representations, or render context.

The whole-input budget selector preserves that complete accounting and admits
every input when it fits, or only the longest exact-estimate lexical prefix when
it does not. The untouched suffix remains explicit immutable budget-exclusion
evidence, including the first-input-exceeds case. Exact admitted, excluded, and
remaining totals are exposed; empty outcomes and upstream failure identities
remain unchanged. It does not allocate section budgets, select excerpts or
representations, or render context.

The repository context-input pipeline coordinator accepts an existing
retrieval result, explicit strict positive candidate and context maxima, and
the existing content-reader and token-estimator ports. It composes the six
completed services without introducing another retrieval, accounting, or
budget-selection decision. Successful results retain their complete nested
source chain; empty-index and no-match outcomes retain the full maximum; and
retrieval, loading, and estimation failures pass through without
reclassification. It does not introduce partial success, rendering,
persistence, source mutation, or CLI registration.

The end-to-end repository context-input application use case is also complete.
It accepts explicit task text, indexed artifacts, known feature modules, both
maxima, and the existing content and estimation ports. It delegates lexical
retrieval and the completed pipeline to their existing coordinators and returns
the final pipeline result unchanged, preserving the complete successful source
chain, empty outcomes, exclusions, and failure identities. It adds no retrieval
or context-building policy.

The completed Phase 3 retrieval contracts are now consumed by the transient
Phase 4 `smc context` interface.

Command:

```bash
smc context "task" --no-llm
```

Exit criteria:

- relevant files rank near top
- mock examples are excluded even with high semantic score
- retrieval trace explains decisions

## Phase 4 — Context Builder

Status: **complete**.

Deliverables:

- token estimator (initial deterministic repository-input estimate contract complete)
- total token accounting and budget fit (initial deterministic contract complete)
- whole-input repository budget selection (initial deterministic contract complete)
- repository context-input application coordination (initial deterministic contract complete)
- end-to-end repository context-input use case (initial deterministic contract complete)
- section budgets (initial deterministic allocation contract complete)
- repository-evidence section-budget handoff (initial deterministic contract complete)
- repository-evidence representation planning (initial full-file contract complete)
- file excerpting (initial deterministic full-file line-range contract complete)
- repository-evidence section serialization (initial deterministic contract complete)
- context-only output-contract section planning (initial deterministic contract complete)
- context-only output-contract section serialization (initial deterministic contract complete)
- context serializer (initial deterministic structured boundary complete)
- task section (initial deterministic planning and structured serialization contracts complete)
- mandatory rules (initial deterministic classified-task planning and structured
  serialization contracts complete)
- architecture constraints (initial deterministic classified-task planning and
  structured serialization contracts complete)
- approved patterns (initial explicit-intent and stack-version planning and structured
  serialization contracts complete)
- context-section aggregation (initial deterministic structured boundary complete)
- warnings (initial hard-filter planning and structured serialization contracts complete)
- context explanation (initial deterministic structured boundary complete)
- stored context packet (initial deterministic payload boundary complete;
  session-owned write port, coordinator, build-and-persist use case, and typed
  read lookup complete; production persistence semantics open)

Commands:

```bash
smc context "task"
```

The previously documented `smc explain-context <id>` command is deferred from
Phase 4. The completed transient JSON interface creates no persisted rendered-
JSON identity, so an ID-based lookup would require a separately approved
persisted rendered-JSON lineage. It must not be connected to
`StoredContextPacket` version 1 without an explicit architecture decision.

Exit criteria:

- packets remain below budget
- required rules are preserved
- outputs are useful without model invocation

The closure audit confirms all three criteria are satisfied by the completed
production JSON path. Independent Qwen JSON estimation accounts for the exact
canonical rendering and fails closed when it exceeds the derived context
maximum; the seven-section aggregation preserves required-rule evidence; and
the transient command emits the useful canonical JSON directly without model
invocation. The deferred ID-based explanation command is not required by these
exit criteria.

The initial section-budget foundation is complete as a separate immutable,
versioned contract. It treats the documented maximum as the complete model
window, subtracts the explicit model-output reserve to derive the total context
maximum, and allocates that derived maximum across seven canonical sections.
Percentage floors plus largest fractional remainder and canonical-order
tie-breaking give exact deterministic totals. Strict integer input and closed
evidence validation reject inconsistent identities, weights, section order,
derived maxima, remainders, and totals. The adjacent deterministic handoff
preserves that full allocation and the complete repository context-input
result, routes only the canonical `repository_evidence` capacity into the
unchanged whole-input prefix policy, and explicitly distinguishes the full
window, total context maximum, and repository-section capacity. It selects or
renders no content.

The first versioned representation-planning contract is also complete. It
preserves that handoff and maps only already-admitted lexical-prefix inputs to
one immutable `full_file` representation each. Complete source metadata,
content, estimates, exclusions, and accounting survive unchanged; existing
failures pass through by identity. Planned representation totals and remaining
repository capacity are exact and remain semantically separate from the full
window and total context maximum.

The initial versioned file-excerpting contract is also complete.
`admitted_full_file_lines` version 1 maps each planned full-file representation
to one exact one-based line-range excerpt without changing content, metadata,
order, estimates, exclusions, or failure objects. It distinguishes planned
representation tokens, excerpt tokens, and remaining repository capacity and
validates complete LF-delimited line evidence and exact accounting. Partial
range selection, rendering, persistence, new ranking policy, and CLI
registration remain future work.

The initial repository-evidence serializer, warnings planner, and structured
warnings serializer are also complete as bounded contracts. Repository
evidence preserves every excerpt and all nested evidence. The
`hard_filter_repository_warnings` version 1 planner projects only existing
hard-filter exclusions in their existing order. The
`canonical_repository_warnings_section` version 1 serializer then maps those
planned warnings one-to-one into immutable structured items while preserving
the complete source plan. Budget-only suffix exclusions remain distinct. None
of these stages creates warning prose or estimates warning tokens, renders a
packet, changes retrieval or budgeting, persists output, or registers context
CLI behavior.

The initial context-only output-contract planner is also complete.
`context_only_output_contract` version 1 preserves the complete structured
warnings section and projects only the four documented required response
elements and two documented prohibitions into separate closed directive types
in canonical order. It performs no rendering, token estimation, budget
allocation or selection, retrieval change, source loading, unrelated section
or packet construction, persistence, mutation, model invocation, or CLI
registration.

The initial output-contract serializer is also complete.
`canonical_output_contract_section` version 1 maps every required response
element and prohibition one-to-one into distinct immutable serialized item
types in canonical order. It preserves the complete output-contract plan and
all nested warnings, evidence, decisions, orders, exclusions, content, line and
accounting values, plus failures by identity. It performs no rendering, token
estimation or allocation, selection, retrieval change, source loading, packet
construction, persistence, mutation, model invocation, or CLI registration.

The initial context serializer is also complete. `canonical_context` version 1
wraps only the completed serialized output-contract section in a closed,
immutable boundary and preserves that exact source and all nested values.
Existing failures pass through unchanged. It does not invent Markdown, build
missing sections or a complete packet, estimate or budget tokens, load sources,
persist or mutate state, invoke a model, or register CLI behavior.

The initial task-section plan and serializer are also complete.
`context_task_section` version 1 accepts explicit validated task text and
extracts the exact existing `TaskClassification` from one complete successful
`SerializedContext`. It preserves both with that source under the canonical
`task` identity. `canonical_context_task_section` version 1 serializes the
complete plan without rewriting the text, classification, or context. Existing
failures pass through by identity. These contracts remain separate from the
existing context, explanation, and stored-packet payloads and add no
interpretation, reclassification, token policy, rendering, other section
content, persistence, model invocation, or CLI behavior.

The initial mandatory-rules planner and structured serializer are also complete.
`classified_task_mandatory_rules` version 1 preserves a complete serialized
task section and complete validated knowledge inventory, selects only active
mandatory items under conservative conjunctive task-scope matching, and orders
them by the existing knowledge-precedence contract. Resolved dimensions must
match; mixed, unknown, or absent task dimensions widen matching so potentially
applicable mandatory items are not silently dropped. Deprecated,
non-mandatory, and out-of-scope items remain in the unchanged source inventory.
Existing upstream failures pass through by identity. The contract adds no date
evaluation or semantic conflict resolution. The adjacent
`canonical_mandatory_rules_section` version 1 serializer maps every selected
item one-to-one and in plan order into immutable structured items, preserving
the complete plan, inventory, task section, content, metadata, provenance, and
validity-date values unchanged. Existing failures again pass through by
identity. These contracts add no token policy, assembly, persistence, Markdown
or JSON rendering, model invocation, or CLI behavior.

The initial architecture-constraints planner and serializer are also complete.
`classified_task_architecture_constraints` version 1 preserves the complete
serialized mandatory-rules section and validated knowledge inventory. It
selects only active `architecture_decision` items under the same conservative
task-scope policy and existing precedence order. Architecture decisions already
emitted as mandatory rules are not duplicated and their identifiers are exposed
as `excluded_as_mandatory_rule_ids`. No other kind, status, source, or inferred
content is used as a fallback. Existing failures pass through by identity. The
adjacent `canonical_architecture_constraints_section` version 1 serializer maps
each selected decision one-to-one and in plan order while preserving the exact
source, plan, mandatory-rule exclusions, and nested chain. These contracts add
no date evaluation, conflict resolution, token behavior, approved-pattern
semantics, assembly, persistence, rendering, model invocation, or CLI behavior.

The initial approved-pattern planner is also complete.
`explicit_intent_stack_approved_patterns` version 1 preserves the complete
serialized architecture section and validated pattern inventory. It selects
only `approved` patterns with an exact supplied task-intent overlap and
compatible versions for every declared stack requirement. Task intents and
numeric dotted project-stack versions are explicit inputs. Supported
constraints use `>=`, `>`, `<=`, `<`, or `==`, with comma-separated clauses
evaluated conjunctively. Every pattern receives a canonical decision in
`(id, metadata_path)` order, including exact matched intents, per-stack checks,
and all applicable closed exclusion reasons. Missing stack evidence,
incompatible versions, and unsupported constraints never match by fallback.
Existing upstream failures pass through by identity. This slice does not
evaluate validity dates, load pattern source files, estimate or allocate tokens,
assemble a packet, render, persist, invoke a model, or register CLI behavior.

The adjacent `canonical_approved_patterns_section` version 1 serializer maps
each selected pattern one-to-one and in plan order into an immutable structured
item. It preserves the exact source `Pattern`, selection decision, every
existing pattern field, and one-based section order. Exact `approved` status is
the only approval evidence; no rationale or source-file content is invented.
The complete plan, inventory, serialized architecture section, and nested source
chain remain unchanged, and existing failures pass through by identity. It adds
no validity-date evaluation, source loading, token behavior, assembly,
rendering, persistence, model invocation, or CLI behavior.

The initial context-section aggregator is also complete.
`canonical_context_sections` version 1 accepts only the complete serialized
approved-pattern result, preserves that exact terminal source, and exposes the
seven already-serialized sections reachable through its nested source chain in
canonical `ContextSectionIdentity` order. Every exposed section is the existing
object; the aggregator does not reconstruct or reserialize one. Closed
validation rejects noncanonical order or sections that do not preserve the one
shared source chain, and existing upstream failures pass through by identity.
This boundary adds no token policy, source loading, validity-date behavior,
approval rationale, rendering, packet construction, persistence, model
invocation, or CLI behavior.

The post-aggregation continuity decision is now accepted in ADR-0005.
`AggregatedContextSections` is the direct structured source for any future
renderer, and no behavior-free assembly wrapper is added. The earlier
`SerializedContext` → `ContextExplanation` → `StoredContextPacket` version 1
lineage remains separate and unchanged rather than being silently connected to
the aggregate or redefined as a rendered seven-section packet. Canonical human
and machine representation, full-packet token accounting, and any future
rendered-packet persistence interface remain unresolved.

The post-aggregation sequencing decision is now accepted in ADR-0006. An exact
renderer must be accepted before full-packet token accounting, and future
accounting must consume one complete rendered representation while preserving
its exact aggregate source. Existing section allocations and repository-input
estimates retain their narrower meanings and cannot establish complete-packet
or cross-format budget fit. No renderer, accounting interface, over-budget
policy, persistence, explanation, model, or CLI integration is introduced.

The next renderer-specification order is now accepted in ADR-0007:
human-readable Markdown is the first exact renderer interface to specify. This
decision does not implement or define that interface, and the documented packet
outline remains conceptual. Renderer identity, version, output type, encoding,
and all exact representation rules remain unresolved. JSON remains a separate
future renderer with separate accounting evidence. Existing aggregate,
stored-packet, token-evidence, persistence, explanation, model, and CLI
constraints remain unchanged.

The exact Markdown renderer interface is now accepted in ADR-0008.
`canonical_context_markdown` version 1 consumes one complete
`ContextSectionsAggregationResult` directly. Success produces immutable
Unicode `text/markdown` with the exact aggregate retained as source evidence;
existing upstream failures pass through by identity. The decision fixes all
headings, projections, dynamic literal fencing, LF whitespace and separators,
the final newline, and empty-section behavior. It deliberately emits no bytes
and no existing token value is promoted to full-packet evidence. The exact
renderer is now implemented.

The Markdown full-packet accounting interface is now accepted in ADR-0009.
`canonical_context_markdown_accounting` version 1 gives the exact
`RenderedContextMarkdown` to one Markdown-specific estimator call, preserves
that object and its complete aggregate, and derives the total context maximum
from the aggregate's existing allocation evidence. It reports exact
within-budget or exceeds-budget differences for a valid non-negative estimate
and one closed Markdown estimation failure for invalid estimator evidence.
Existing upstream failures pass through by identity without estimator access.
The interface adds no algorithm or production estimator adapter, encoding,
bytes, JSON sharing, over-budget mutation, persistence, ownership, explanation,
model invocation, CLI behavior, or change to the version 1 stored-packet
lineage. The deterministic interface is now implemented and tested through an
injected application-seam estimator; a production estimator remains deferred.

The next Phase 4 work order is now accepted in ADR-0010: specify the production
Markdown estimator adapter before defining over-budget policy or the independent
JSON renderer. The decision closes no adapter semantics and adds no code;
algorithm, tokenizer, model relationship, dependency, configuration, identity,
exception handling, and implementation remain unresolved. The accepted
Markdown rendering and accounting contracts remain unchanged,
`exceeds_budget` still grants no mutation authority, and future JSON rendering
and accounting remain separate.

ADR-0011 now accepts the complete adapter contract and leaves implementation as
the next unblocked slice. `qwen35_27b_context_markdown_tokenizer` version 1 uses
exactly `tokenizers==0.23.1` and the digest-pinned local
`Qwen/Qwen3.5-27B` tokenizer artifact. Eager construction verifies and retains
one per-adapter tokenizer; estimation passes the complete unchanged Unicode
Markdown through one encode call with no added special tokens, truncation,
padding, network, retry, or fallback. The response preserves the same rendered
object, while adapter exceptions remain outside the unchanged ADR-0009 result
union. The production adapter is now implemented and tested directly through
the existing estimator port and Markdown accountant. Artifact provisioning,
configuration-schema and CLI wiring, over-budget policy, and JSON rendering
remain future work. No stored-packet lineage or `TaskSession` constraint
changes.

ADR-0012 selects the response to a successful Markdown `exceeds_budget` result
as the next Phase 4 interface to specify before opening JSON or runtime
composition. The decision adds no response implementation or mutation
authority. ADR-0009's upstream bypass, exact rendered evidence, one estimator
call, validation order, and immutable successful accounting outcomes remain
unchanged; runtime wiring, configuration, CLI behavior, JSON rendering and
accounting, persistence, model invocation, and the stored-packet lineage remain
unresolved.

ADR-0013 now accepts `fail_closed_context_markdown_budget_response` version 1.
The response performs one ordered dispatch over the completed accounting-result
union. Existing upstream and Markdown estimation failures and successful
within-budget accounting pass through by identity. Successful over-budget
accounting produces a terminal typed failure that preserves the exact accounting
object and all nested evidence without changing its successful ADR-0009 meaning.
The contract grants no truncation, omission, reallocation, re-rendering,
re-estimation, retry, mutation, persistence, model, JSON, configuration, CLI, or
runtime authority. The contract is now implemented and tested directly at the
application seam; runtime integration, artifact provisioning, and the
stored-packet lineage remain unchanged.

ADR-0015 accepts `canonical_context_json` version 1 as the exact independent
JSON renderer, and its application seam is now implemented and tested. It
projects the seven canonical section values from the direct aggregate into one
complete compact deterministic Unicode JSON text, preserves the exact aggregate
by identity, and passes existing upstream failures through unchanged. It does
not derive from Markdown or introduce accounting, budget response, persistence,
runtime, CLI, configuration, or stored-packet behavior.

ADR-0016 selects independent JSON full-packet accounting as the next smallest
bounded Phase 4 interface to specify. This work-order decision defines no
accounting identity, estimator, maximum traversal, validation, outcome,
failure, response, or implementation. A future exact contract must consume the
complete `RenderedContextJson`, preserve that object and its exact aggregate by
identity, and obtain representation-specific evidence for the entire accepted
JSON text. ADR-0009 Markdown accounting and ADR-0013's terminal fail-closed
response remain unchanged and cannot establish JSON cost, fit, or fallback
authority. Bounded recovery, tokenizer-artifact provisioning, runtime wiring,
configuration, CLI, persistence, model invocation, and the separate stored
packet lineage remain future work.

ADR-0017 accepts `canonical_context_json_accounting` version 1 as the exact
independent JSON accounting interface. It measures the entire completed JSON
Unicode text in one call through a JSON-specific estimator port, retains the
exact rendering and aggregate objects, validates estimator evidence in a fixed
order, derives the one authoritative total context maximum from the preserved
allocation chain, and produces JSON-specific immutable `within_budget` or
`exceeds_budget` evidence. Existing upstream failures bypass the estimator and
pass through unchanged by identity. JSON and Markdown types and evidence remain
independent; ADR-0009 accounting, ADR-0013's terminal response, and the separate
stored-packet lineage are unchanged. The interface is now implemented and
tested directly with a test estimator. Production JSON estimation, an
over-budget JSON response, provisioning, runtime wiring, configuration, CLI,
persistence, retry, fallback, recovery, mutation, re-rendering, model
invocation, and lineage changes remain future work.

ADR-0018 selects a production JSON token-estimator adapter as the next smallest
bounded Phase 4 interface to specify. This work-order decision defines no
algorithm, tokenizer, target-model relationship, artifact, dependency,
identity, configuration, adapter contract, exception behavior, or
implementation. The future specification must satisfy the existing JSON-only
port for the complete exact `RenderedContextJson`, retain that rendering by
identity, and remain completely separate from Markdown adapters,
implementations, identities, estimates, accounting, and responses. JSON
over-budget behavior, artifact provisioning, runtime wiring, persistence,
encoding, packet bytes, CLI/configuration behavior, recovery, mutation, model
invocation, and the separate stored-packet lineage remain unresolved.

The subsequent bounded JSON slices are now complete. The independent
`Qwen35ContextJsonTokenEstimator`, fail-closed JSON budget response,
`DeterministicContextJsonProductionCoordinator`, and
`DeterministicContextJsonUseCase` preserve the complete JSON-only evidence chain
from raw task and indexed artifacts through the terminal budget response. The
production bootstrap now loads the latest completed repository snapshot and the
configured knowledge and pattern inventories, composes the filesystem content
reader, existing repository-input estimator, and independent Qwen JSON
estimator, and invokes that unchanged use case. Tokenizer location, task
intents, project stack versions, candidate limit, model window, and output
reserve remain explicit runtime inputs. The Phase 4 closure audit selected
transient canonical rendered JSON rather than a new persisted lineage for the
first external interface. A successful
within-budget result is written directly to stdout; every existing upstream,
JSON-estimation, or fail-closed over-budget result emits no context and exits
nonzero. The command is now implemented and acceptance-tested. It adds no
output envelope, rendered-JSON persistence, stored-packet connection, model
invocation, retry, fallback, recovery, truncation, omission, or reallocation
behavior.

The initial context explainer is also complete.
`canonical_context_explanation` version 1 wraps that exact
`SerializedContext` in a closed, immutable evidence boundary. Its preserved
source chain already exposes the documented included items, provenance,
lexical scores and reasons, token estimates, hard-filter policy effects, and
hard-filter and budget exclusions. Existing failures pass through by identity.
It adds no prose or duplicate projection, changes no existing decision, and
does not load sources, render or persist a packet, invoke a model, or register
CLI behavior.

The initial stored-context packet payload boundary is also complete.
`canonical_stored_context_packet` version 1 wraps that exact
`ContextExplanation` in a closed, immutable `StoredContextPacket`. It preserves
the complete nested model chain and passes existing failures through by
identity. The accepted architecture names SQLite for context packets and now
assigns a persisted packet to one `TaskSession`, with at most one replaceable
packet per session. The owning `TaskSession.id` is both packet identity and
lookup evidence; no field is added to the canonical payload. The read-only port
returns a packet or `None`, and its application lookup returns an existing
packet unchanged or an explicit typed `not_found` result with the supplied
session id. Duplicate-payload, timestamps, lifecycle, retention, cleanup,
schema, migration, adapter, and CLI behavior remain unresolved. Actual
persistence through a production mechanism remains a future architecture
decision. The
write-only application port and coordinator now replace by supplied session id
only after a successful packet build, return the exact packet unchanged after a
successful call, and pass upstream failures through by identity without a port
call. A narrow application use case composes that coordinator with the existing
deterministic packet builder from the explanation result and supplied session
id. These modules add no adapter, schema, migration, metadata, or persistence
failure policy. ADR-0004 records the accepted interfaces and remaining
constraints. Stored-packet rendering and stored-packet CLI registration also
remain future work and are not part of the completed transient JSON lineage.

## Phase 5 — Benchmark

Status: **in progress — local `user_prompt_only` foundation complete; empirical
four-baseline gate open**.

Deliverables:

- benchmark task format
- baseline runners
- trace storage
- human scoring sheet
- report generation

Exit criteria:

- one accepted real-work suite is executed under all four documented baselines;
- comparable immutable evidence preserves the same suite tasks and repository pins;
- retrieval, context-size, runtime, and authenticated human-score evidence needed by
  the documented success criteria is available without reconstruction or mutation;
- the existing success criteria in `docs/10-benchmark-and-observability.md` can be
  evaluated without inventing a new threshold, grade, ranking, or statistical claim;
- only then may the Phase 5 decision gate authorize later coding-execution work.

### Slice 37 completion audit

Slice 37 is implemented at commit `242102e1c413e18d1163335055777f1a68aa7339`.
The local repository now provides:

- canonical benchmark task, suite, exact JSON, loading, preparation, retrieval
  scoring, aggregation, and comparison contracts for the four closed baseline
  identities;
- a complete production `user_prompt_only` path from canonical suite loading through
  one OpenAI-compatible invocation per task, runtime observations, immutable trace-set
  JSON, schema-version-3 SQLite persistence, configuration, diagnostics, composition,
  and `smc benchmark run`;
- immutable completed human scoring sheets, legacy and authenticated submission,
  human-only reports, exact aggregation and comparison, and comparison reporting;
- local proof authentication, canonical scorer identity, atomic immutable provenance,
  provenance reporting, and one-time exclusive local-registry initialization;
- sanitized closed failures and dedicated exit codes through 14, with deterministic
  unit, integration, architecture, and acceptance coverage and no requirement that
  tests execute a model or use a real network.

The roadmap text that named Slice 37 as the next implementation was stale. Slice 37
added no proof generation or credential lifecycle, changed no configuration or stored
document schema identity, and preserved the exact model-weights identity
`unsloth/Qwen3.8-27B-NVFP4` at revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`.

The remaining work is divided by ownership:

- **deterministic local work after decisions**: define and implement input preparation,
  orchestration, trace evidence, persistence, reporting, and CLI composition for
  `agents_md`, `manually_selected_files`, and `smc_context_packet`;
- **product and evidence-lineage decisions**: select authoritative AGENTS.md scope and
  ordering, manual-selection authority and representation, and the exact Phase 4
  context representation and persistence lineage used by the SMC baseline;
- **security, persistence, and lifecycle decisions not required by the empirical gate**:
  registry growth, proof rotation or recovery, mutable scorer profiles, post-hoc
  attribution, correction or replacement, timestamps, audit logs, and retention;
- **external work**: obtain an accepted 20–30-task real-work suite and pinned repository
  revisions, provision the exact checkpoint behind the configured endpoint, execute
  the model, and collect empirical evidence. These require model execution, credentials
  or local serving infrastructure, and real project data outside this session.

The initial immutable `canonical_benchmark_task` version 1 domain contract is
complete. It pins task identity, documented task category, exact prompt,
repository version, and the required/forbidden artifact, knowledge, and
approved-pattern ground truth needed for later retrieval metrics. It deliberately
adds no serialized task-file format, loader, suite manifest, runner, trace
persistence, report, CLI, model, or Phase 4 runtime behavior.

The immutable `canonical_benchmark_retrieval_observation` version 1 and
`exact_benchmark_retrieval_scorer` version 1 contracts are also complete. They
compare only explicitly supplied artifact paths, knowledge IDs, and
approved-pattern IDs with `BenchmarkTask.expected_evidence`. The score records
the exact identity sets and integer numerator/denominator counts for
selected-file precision and recall, forbidden artifact inclusion, required
knowledge inclusion, and approved-pattern inclusion. Empty denominators remain
explicit `0/0` evidence. This slice adds no loading, suite, persistence,
runner, report, CLI, model, context-rendering, or Phase 4 behavior.

The immutable in-memory `canonical_benchmark_suite` version 1 contract is now
complete. It gives an explicitly supplied non-empty set of `BenchmarkTask`
values a stable suite ID, rejects duplicate task IDs, and orders tasks by their
stable IDs while preserving every supplied task object, repository pin, and
expected evidence unchanged. It adds no task-file encoding or loading,
discovery, persistence, runner, score aggregation, report, CLI, model,
context-token, runtime-observation, context-rendering, or Phase 4 behavior.

The immutable in-memory `canonical_benchmark_retrieval_observation_set` version
1 contract is also complete. For one explicitly supplied `BenchmarkSuite`, it
requires exactly one explicitly supplied `BenchmarkRetrievalObservation` per
suite task ID, rejects duplicate, missing, and unknown task IDs, and orders the
bindings by the suite's canonical task order. It preserves the complete suite,
tasks, repository pins, expected evidence, and observations unchanged. It adds
no scoring or aggregation, task-file encoding or loading, discovery,
persistence, runner, report, CLI, model, context-token, runtime-observation,
context-rendering, or Phase 4 behavior.

The deterministic in-memory `canonical_benchmark_retrieval_score_set` version
1 contract is now complete. It applies `exact_benchmark_retrieval_scorer`
version 1 independently to every canonical task/observation pair, preserves
the complete supplied observation set and every nested source object unchanged,
and emits exactly one task-keyed `BenchmarkRetrievalScore` per suite task in
canonical suite order. Every per-task scorer identity and exact numerator,
denominator, count, and identity-set record is preserved without aggregation.
It adds no averages, floating-point values, thresholds, loading, discovery,
persistence, runner, report, CLI, model, context-token, runtime-observation,
context-rendering, or Phase 4 behavior.

The deterministic in-memory
`canonical_benchmark_retrieval_micro_aggregation` version 1 contract is now
complete. It retains the complete supplied `BenchmarkRetrievalScoreSet` and
every nested source object unchanged, then independently sums the exact
integer numerator and denominator counts for each of the five retrieval
metrics. Each task-level `0/0` contributes exactly `+0/+0`, preserving its
unchanged identity and count evidence in the source score set without inventing
an applicability value. It adds no floating-point values, macro averages,
thresholds, loading, discovery, persistence, runner, report, CLI, model,
context-token, runtime-observation, context-rendering, or Phase 4 behavior.

The immutable in-memory
`canonical_benchmark_retrieval_aggregation_set` version 1 contract is now
complete. It accepts a non-empty explicitly supplied subset of completed micro
aggregations under the four closed documented baseline identities, rejects
duplicate baseline identities, orders bindings by the documented A–D baseline
order, and requires every aggregation to preserve the same benchmark suite.
Every supplied aggregation, complete score set, nested source object, and exact
integer numerator and denominator remains unchanged. It does not require all
four baseline results, compare baselines, calculate relative improvement,
define zero-denominator comparison semantics, introduce floating-point values
or thresholds, or add loading, discovery, persistence, runners, reports, CLI,
model, context-token, runtime-observation, context-rendering, or Phase 4
behavior.

The immutable in-memory `canonical_benchmark_retrieval_comparison_set` version
1 contract is now complete. It retains the complete supplied aggregation set
and every nested source object unchanged, and emits all unique unordered pairs
of its explicitly supplied baselines in canonical A–D order; one baseline emits
no pairs. Every metric comparison retains both exact integer ratio records and
an explicit metric direction. Positive denominators are ordered using integer
cross products. If either denominator is zero, the outcome is
`not_comparable`; no quotient or other value is invented. The slice adds no
percentage, relative improvement, floating-point value, threshold, loading,
discovery, persistence, runner, report, CLI, model, context-token, runtime
observation, context rendering, or Phase 4 behavior.

The immutable `canonical_benchmark_suite_json` version 1 document contract and
pure in-memory serializer are now complete. They serialize one explicitly
supplied `BenchmarkSuite` in exact declared field order with canonical nested
collection order, compact separators, ASCII JSON escaping, UTF-8 encoding, and
exactly one terminal LF. The result preserves the complete source suite and
every nested object unchanged. Its identity and evidence remain independent of
Markdown, every Phase 4 object, and both context-rendering lineages. This slice
adds no loading, discovery, persistence, runner, report, CLI, model, human
evaluation, token or runtime observation, retry, fallback, recovery,
truncation, omission, reallocation, stored-context, or explain-context
behavior.

The immutable `canonical_benchmark_suite_json_decoder` version 1 result
contract and pure in-memory decoder are now complete. They accept only the
byte-exact canonical suite JSON document, preserve the complete supplied bytes
unchanged in every outcome, and return a validated `BenchmarkSuite` on
success. This slice explicitly approves strict UTF-8 decoding only here. A BOM,
malformed UTF-8, malformed JSON, duplicate object keys, unsupported suite or
task identities, schema failures, and semantically equivalent noncanonical
documents map to closed deterministic failure reasons. Only the noncanonical
case also retains the exact canonical replacement bytes. It adds no filesystem
or package discovery, persistence, runner, report, CLI, model, human
evaluation, context-token or runtime observation, retry, fallback, recovery,
truncation, omission, reallocation, stored-context, explain-context, Markdown,
or Phase 4 behavior.

The immutable `canonical_benchmark_suite_json_loader` version 1 result and
read-only filesystem adapter are also complete. They accept exactly one
explicit absolute path, follow an explicitly supplied symlink only to a regular
file, and perform one bounded raw-byte read under the repository's fixed 2 MiB
default file limit. Mode, device, inode, size, modification, and resolved-target
evidence must remain stable before, during, and after reading. Missing,
non-regular, inaccessible, changed-during-read, and oversized inputs return
closed failure evidence without host exception details. Stable input is passed
unchanged to the existing decoder, and the complete decoder result and all its
byte evidence are retained by identity. This slice adds no repository-relative
identity, discovery, persistence, runner, report, CLI, model, human evaluation,
context-token or runtime observation, retry, fallback, recovery, truncation,
omission, reallocation, stored-context, explain-context, Markdown, or
context-rendering behavior.

The immutable deterministic `canonical_benchmark_task_preparation` version 1
contract is now complete. From one successful explicit-path loader result and
one existing baseline identity it selects exactly one explicit task ID. It
passes decoder failures through unchanged and returns closed canonical
available-task evidence for an unknown ID. Success retains the complete load,
byte, decoder, suite, selected-task, repository-version, and expected-evidence
chain unchanged. This is preparation only: it adds no repository checkout,
package or filesystem discovery, additional loading, context construction,
baseline or model execution, runner configuration, observation, persistence,
trace, report, CLI, retry, fallback, recovery, truncation, omission,
reallocation, stored-context, explain-context, Markdown, or rendering behavior.

The immutable deterministic
`canonical_user_prompt_only_baseline_input_preparation` version 1 contract is
now complete. It accepts the existing task-preparation result, passes its
task-selection and decoder failures through unchanged, and for exactly a
successful `user_prompt_only` preparation exposes only the selected task's
exact prompt. The result preserves the full upstream loader-byte, decoder,
suite, task, repository-pin, expected-evidence, and baseline-identity chain by
identity. Other successful baseline identities return closed unsupported
evidence. System prompts, repository content, context, and all executable-runner
configuration remain absent and future work. No baseline or model is executed.

The immutable deterministic `canonical_user_prompt_only_run_specification`
version 1 contract is now complete. It preserves that entire successful input
preparation chain and describes exactly one future invocation of
`unsloth/Qwen3.8-27B-NVFP4` weights pinned to Hugging Face revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. The tokenizer digest is not used as
a weights identity. System-prompt absence is explicit and the invocation has
only one `user` message with the unchanged task prompt. The closed generation
configuration uses greedy decoding, enables thinking, and limits output to
32,768 new tokens; the native 262,144-token context remains checkpoint
metadata. Unsupported well-formed configuration returns closed evidence, and
all existing baseline-input, task-preparation, and decoder failures pass
through unchanged. Adapter and runtime mapping, transport, tokenization,
chat-template execution, context-limit enforcement, timeouts, hardware,
numeric representation, batching, stopping, response capture, observation,
persistence, and model execution remain future work. No other Phase 5 or
context behavior is connected.

The adapter-neutral `canonical_user_prompt_only_invocation_result` version 1
contract is now complete. An injected runner port accepts exactly one
successful canonical run specification and returns immutable evidence carrying
that same specification object and exact raw generated text. A successful
result preserves the complete upstream source chain by identity. Existing
run-specification, baseline-input, task-preparation, and decoder failures pass
through unchanged without invoking the runner. Runner exceptions and
inconsistent, missing, invalid, or empty output evidence return closed
sanitized failures. Runtime identity/version, elapsed time, token counts, stop
reasons, and all other observations remain deferred. Only a deterministic
in-memory test double exercises the seam; no production adapter, real model,
weights access, tokenizer, transport, persistence, trace, report, CLI, retry,
fallback, recovery, truncation, omission, reallocation, stored-context,
explain-context, Markdown, or context-rendering behavior is added.

The immutable `canonical_user_prompt_only_invocation_result_set` version 1
contract is now complete. For one explicitly supplied `BenchmarkSuite`, it
requires exactly one successful canonical user-prompt-only invocation result
per task and exposes bindings in canonical suite order. It rejects duplicate,
missing, unknown, mismatched, noncanonical, and disconnected evidence. Every
preserved source chain must reach the exact supplied suite object, its matching
task object, the `user_prompt_only` baseline, and the immutable
`unsloth/Qwen3.8-27B-NVFP4` revision. The supplied suite, results, run
specifications, preparations, loader bytes, decoder results, tasks, repository
pins, and expected evidence remain identity-preserved. Runner failures remain
outside this successful-result set and require a later execution-attempt set.
Runtime identity, elapsed time, token counts, and stop reasons remain future
observations. Construction is purely in memory, invokes no runner, and adds no
production adapter, model access, transport, persistence, trace, report, CLI,
retry, fallback, recovery, context, or rendering connection.

The immutable `canonical_user_prompt_only_execution_attempt_set` version 1
contract is now complete. It accepts only already-created
`UserPromptOnlyInvocationSuccess` and sanitized
`UserPromptOnlyInvocationFailure` evidence, both of which crossed the runner
boundary, and requires exactly one such attempt per task of one explicitly
supplied `BenchmarkSuite`. Upstream run-specification, baseline-input,
task-preparation, decoder, and loader failures remain outside the set. Version
1 needs no attempt identity beyond the stable suite task ID. The set derives
that ID from each preserved selected-task chain, rejects duplicate, missing,
unknown, mismatched, noncanonical, and disconnected evidence, and exposes
attempts in canonical suite task order. Every source chain preserves the exact
supplied suite and matching task objects, `user_prompt_only` baseline, and
immutable `unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. Construction is purely in memory
and invokes no runner. Runtime identity, elapsed time, token counts, stop
reasons, and other observations remain a separate future contract. The
existing Qwen3.5 tokenizer-estimator contracts are unchanged; migration to a
confirmed Qwen3.8 tokenizer artifact and its exact artifact digest remains a
separate architectural decision. Remaining Phase 5 work includes the other
baseline runners, runtime observations, trace storage, human scoring, and
report generation, subject to the existing decision gate and exclusions.

The adjacent immutable `canonical_user_prompt_only_runtime_observation` version
1 contract is now complete for exactly one already-created execution attempt.
It preserves that `UserPromptOnlyTaskExecutionAttempt` and every explicitly
supplied observation-evidence object by identity, uses the existing suite task
ID without a separate attempt ID, and accepts both successful and sanitized
failed attempts. It remains separate from execution evidence, any future trace
storage, and reporting.

Runtime evidence is limited to the observable OpenAI-compatible API protocol,
its reported `vllm` identity, and either a complete matching version and opaque
`system_fingerprint` or a closed unavailable reason; no provider identity is
inferred. Elapsed time is supplied caller-observed monotonic duration in whole
milliseconds from zero through the signed 64-bit maximum. Success requires that
duration, while failure may record that timing was unavailable. Available token
counts come only from the complete API `usage` triple, require exact
`total = prompt + generated` consistency and the existing generation bound, and
retain tokenizer identity as `unavailable_from_api`. Missing usage is explicit
unavailable evidence, never a local estimate. The Qwen3.5 estimators remain
unchanged and their Qwen3.8 tokenizer-artifact migration remains separate.

Termination evidence accepts only `stop` and `length` with an explicitly null
additional `stop_reason`; `length` remains a successful result when the existing
invocation output is valid and non-empty. Sanitized failures may preserve
available evidence or use closed failed-attempt unavailable reasons. Unsupported,
partial, inconsistent, out-of-bound, or outcome-incompatible evidence fails
closed. The contract performs no runner invocation, timing, tokenization,
filesystem or model access, persistence, trace storage, report, or CLI behavior.

The immutable `canonical_user_prompt_only_runtime_observation_set` version 1
contract is now complete over one already-created canonical execution-attempt
set and explicitly supplied already-created runtime observations. It uses each
observation's preserved source-attempt task ID as the only version 1 key,
requires exactly one observation per attempt, rejects duplicate, missing,
unknown, mismatched, noncanonical, and disconnected evidence, and follows the
attempt set's canonical task order. The complete attempt set, each task attempt,
each observation, and every nested evidence object remain unchanged and
identity-preserved. Both successful and sanitized failed attempts retain the
single-attempt rules. Construction is purely in memory and adds no runner,
timing, tokenization, filesystem or model access, aggregation, persistence,
trace storage, report, or CLI behavior.

Remaining Phase 5 work includes the other three baseline runners, baseline and
model-result trace evidence, trace-storage identity and persistence semantics,
the human scoring sheet, report generation, and the existing decision gate.
The accepted version 1 trace identity assigns one explicitly supplied `run_id`
to one complete suite execution under one baseline. A task trace is identified
by `(run_id, task_id)`, while suite, baseline, repository revision, attempt,
observation, and model identity remain derived from preserved canonical source
evidence. The immutable `canonical_user_prompt_only_trace` version 1 contract
now preserves one exact attempt and its exact observation under that key,
rejecting disconnected or noncanonical evidence without runner, filesystem,
aggregation, persistence, report, or CLI behavior. The adjacent immutable
`canonical_user_prompt_only_trace_set` version 1 contract requires exactly one
same-run trace per source observation, rejects incomplete, unknown,
noncanonical, mixed-run, or disconnected evidence, and exposes traces in
canonical source task order while preserving the complete source chain by
object identity. Persistence remains the next slice.
The persistence-neutral storage seam is now complete for whole trace sets under
their run IDs. It permits only identity-preserving idempotent create, rejects a
different object under an occupied ID without replacement, and returns closed
found, not-found, unavailable, conflict, or invalid-stored-evidence results.
No production adapter, schema, migration, timestamp, lifecycle, retention,
retry, recovery, report, or CLI behavior is introduced.

The `canonical_user_prompt_only_trace_set_json` version 1 serialization
contract accepted in ADR-0020 is now complete, together with its fail-closed
`canonical_user_prompt_only_trace_set_json_decoder` version 1 counterpart and
acceptance-tested round-trip guarantees. One complete version 1 trace set has
exactly one deterministic compact ASCII UTF-8/LF JSON byte representation. The
document embeds the shared canonical suite exactly once and records only the
newly observed per-task free evidence — loader source path, closed invocation
outcome, and the four runtime-observation evidence unions — in canonical suite
order; every other chain value, including the immutable
`unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` runner configuration, remains fixed
by the closed version 1 contracts. Serialization fails closed with sanitized
`noncanonical_trace_set` evidence. Decoding rebuilds one connected trace set
around one shared suite object so the existing identity validators pass,
returns closed sanitized failures for BOM, malformed UTF-8 or JSON, duplicate
keys, unsupported document identities, schema or identity-breaking input, and
rejects semantically equivalent noncanonical documents while retaining the
exact canonical replacement bytes. Serialize-then-decode yields an equal
canonical trace set and decode-then-serialize reproduces the exact canonical
bytes. No filesystem, storage adapter, SQLite schema, migration, model,
network, report, retry, fallback, recovery, or CLI behavior is added.

ADR-0021 now selects the production trace-set persistence mechanism: a SQLite
document store holding exactly one row per benchmark suite run, keyed by the
explicit `run_id`, whose authoritative stored value is the exact canonical
trace-set JSON version 1 byte sequence. Byte equality per ADR-0020 is the
stored equality judgment, so byte-equal canonical content is the
identity-preserving idempotent-create case while byte-different content
surfaces closed `already_exists` evidence without replacement. Every lookup
must pass the stored bytes through the existing fail-closed canonical decoder,
and undecodable or run-ID-mismatched stored documents must surface as closed
`invalid_stored_evidence`, never as `storage_unavailable` or a repaired
object. Relational decomposition of trace evidence and a filesystem
file-per-run store are rejected; stored rows are immutable and no second
authoritative representation exists. The decision adds no code: table shape,
migration and database-file placement, configuration, the exact adapter
contract including undecodable-document port mechanics, timestamps, lifecycle,
retention, retry, recovery, report, and CLI behavior remain future slices.

ADR-0022 now fixes the trace-set table shape and its migration placement. The
document store opens a separately versioned benchmark trace database with its
own packaged contiguous migration lineage in
`smc.adapters.persistence.benchmark_migrations`, beginning at version 1 under
the existing lineage discipline; joining the artifact-index lineage as
version 5 is rejected because immutable benchmark evidence must not share a
file, lifecycle, or exact-version diagnostics with the rebuildable repository
index, and a generic multi-baseline document table is rejected as speculative.
Migration 1, `001_user_prompt_only_trace_sets.sql`, creates the
`schema_version` bookkeeping table and a two-column
`user_prompt_only_trace_sets` table — `run_id TEXT` as sole primary key and
`document BLOB` holding the exact canonical trace-set JSON version 1 bytes —
declared `STRICT, WITHOUT ROWID` with non-empty CHECK floors, so stored bytes
stay verbatim, no surrogate or derived column exists, and unique-key insert
remains the native conflict judgment. No secondary index, foreign key,
trigger, timestamp, or baseline column is added. The decision adds no code:
database file location and name, configuration, the exact adapter contract
including undecodable-document port mechanics, initializer and CLI wiring,
packaging, diagnostics, timestamps, lifecycle, retention, retry, recovery,
report, and CLI behavior remain future slices.

ADR-0023 now fixes the exact trace-set SQLite adapter contract against the
unchanged seam. The port module declares one closed argument-free marker
exception, `UserPromptOnlyTraceSetInvalidStoredEvidenceError`, as the seam's
only channel for stored documents that cannot be returned as objects; the
coordinator catches exactly that type ahead of its generic handler and
reports closed `invalid_stored_evidence`, while every other adapter exception
still becomes `storage_unavailable`. Port signatures, result unions, and the
coordinator's post-lookup re-validation are unchanged. The adapter's fixed
obligations are serialize-on-create with the existing canonical serializer,
plain unique-key insert as the sole conflict detector returning `None` on
fresh insert, byte-equality conflict judgment returning the exact supplied
object when stored bytes are equal and the fail-closed-decoded stored set
when they differ, decode-on-read through the existing canonical decoder with
undecodable or run-ID-mismatched stored bytes raising the marker on every
read path, bare marker raising with no exception text, `None` reserved for
fresh insert and absence only, and insert-plus-single-row-read as the only
statements. Widening the port return type, reusing `None` for invalid
evidence, and classifying exceptions by content are rejected. The decision
adds no code: the implementation, database file location and name,
configuration, initializer and CLI wiring, packaging force-includes,
diagnostics, timestamps, lifecycle, retention, retry, recovery, report, and
CLI behavior remain future slices.

The accepted trace-set SQLite adapter contract is now implemented. The port
module declares the closed argument-free
`UserPromptOnlyTraceSetInvalidStoredEvidenceError`, and the coordinator
catches exactly that type ahead of its generic handler in both store and get,
reporting closed `invalid_stored_evidence` while every other adapter
exception still becomes `storage_unavailable`. The packaged
`smc.adapters.persistence.benchmark_migrations` lineage begins at version 1
with the fixed `001_user_prompt_only_trace_sets.sql`, applied transactionally
under the same contiguous lineage discipline as the artifact index through
one shared migration runner. The production
`SQLiteUserPromptOnlyTraceSetStore` is constructed from an explicitly
supplied database path and satisfies the fixed obligations: create serializes
through the existing deterministic serializer and inserts under the unique
run-ID key, byte-equal stored content is the idempotent case returning the
exact supplied object, byte-different stored content returns the
fail-closed-decoded stored set so the coordinator reports closed
`already_exists` without replacement, every read of stored bytes passes
through the existing canonical decoder with undecodable or run-ID-mismatched
documents raising the bare marker, `None` means exactly fresh insert and
absence, and only inserts and single-row reads are issued. Unit, integration,
and acceptance tests cover the seam mapping, migration lineage, idempotent
create, conflict, lookup, absence, undecodable-document, run-ID-mismatch, and
unavailable-database paths. The production database file location and name,
configuration, initializer and CLI wiring, packaging force-includes,
diagnostics, timestamps, lifecycle, retention, retry, recovery, report, and
CLI behavior remain future slices.

ADR-0024 now fixes the benchmark trace database location, configuration, and
wiring. The production database is one SQLite file named
`benchmark-traces.db`, defaulting to `.smc/benchmark-traces.db` under the
configured project root and never sharing the artifact index file. The
configuration surface is one defaulted `benchmark_traces_path` field on the
existing `storage` section, keeping configuration `schema_version` 1,
rendered in the default configuration, resolved against the project root
exactly like the artifact index path, and validated fail-closed so the two
resolved database paths always differ. The initializer mirrors the artifact
index: `FilesystemProjectWorkspace` gains a second injected initializable
trace-store factory invoked at the workspace default path and reported as
created or existing, the composition root supplies the production
`SQLiteUserPromptOnlyTraceSetStore`, and `smc init` only creates missing
files and applies forward migrations without ever resetting stored benchmark
evidence. Every numbered benchmark migration `.sql` receives its own
explicit wheel force-include entry under the artifact-index packaging
discipline, beginning with `001_user_prompt_only_trace_sets.sql`. A
hardcoded unconfigurable path, a new top-level benchmark configuration
section, and lazy creation on first benchmark write are rejected. The
decision adds no code: the configuration field, loader resolution and
equality validation, default rendering, initializer and composition-root
wiring, packaging entries, and their tests are the next slice, while
diagnostics coverage, timestamps, lifecycle, retention, retry, recovery,
report, and CLI behavior remain future slices.

The accepted benchmark trace database location, configuration, and wiring
are now implemented. `StorageConfig` carries the defaulted
`benchmark_traces_path` field at `.smc/benchmark-traces.db` under
configuration `schema_version` 1, the rendered default configuration emits
the key under `storage`, and the YAML loader resolves a relative value
against the resolved project root exactly like the artifact index path and
rejects, fail-closed, a resolved benchmark trace database path equal to the
resolved artifact index path. `FilesystemProjectWorkspace` accepts a second
injected initializable trace-store factory, constructs it at the workspace
default `.smc/benchmark-traces.db` during `smc init`, and reports the file
as created or existing exactly as `.smc/smc.db` is reported; the composition
root supplies the production `SQLiteUserPromptOnlyTraceSetStore` as that
factory, and re-initialization never resets stored benchmark evidence.
`001_user_prompt_only_trace_sets.sql` has its own wheel force-include entry
under the artifact-index packaging discipline, with a packaging test
asserting every packaged migration of both lineages keeps an explicit
entry. Unit and acceptance tests cover the configuration default, loader
resolution, path-equality rejection, initializer reporting, migrated
benchmark schema, and evidence preservation across repeated `smc init`.
Diagnostics coverage, timestamps, lifecycle, retention, retry, recovery,
report, and CLI behavior remain future slices.

ADR-0025 now fixes the `smc doctor` diagnostics coverage for the benchmark
trace database as exactly three checks. `benchmark-traces-path`, beside the
existing `sqlite-path` in the environment probe, verifies the resolved
benchmark trace database path and parent accessibility.
`benchmark-traces-initialization` proves the packaged benchmark migration
lineage initializes a fresh throwaway database at the supported benchmark
schema version. `benchmark-traces-schema` verifies, over one read-only
connection, that the configured file exists with non-empty contiguous
`schema_version` bookkeeping equal to the supported benchmark lineage
version exactly, the closed ADR-0022 expected tables, and a passing
integrity check, failing a missing file toward `smc init` and an
incompatible schema toward backup plus forward migration. The discipline
runs only against the separately versioned benchmark lineage, never the
artifact-index `SCHEMA_VERSION`. `DiagnosticConfiguration` gains the
resolved `benchmark_traces_path` beside the artifact-index path, the
`resolved-paths` message additionally reports it, probe port signatures
stay unchanged, and the fixed report order places the new checks
immediately after their artifact-index counterparts. Extending
`sqlite-schema` across both databases, duplicating `sqlite-runtime`,
warning instead of failing on a missing database, and deferring diagnostics
are rejected. Diagnostics never create, migrate, repair, or delete stored
evidence. The decision adds no code: the checks, the configuration-evidence
field, the ordering entries, and their tests are the next slice, while
timestamps, lifecycle, retention, retry, recovery, report, and CLI behavior
remain future slices.

The accepted benchmark trace database diagnostics are now implemented at the
existing seams. `DiagnosticConfiguration` carries the resolved
`benchmark_traces_path` beside the artifact-index path and the
`resolved-paths` message reports it. The environment probe emits
`benchmark-traces-path` beside `sqlite-path` through the shared
database-path accessibility predicate. The SQLite probe emits
`benchmark-traces-initialization` over a fresh throwaway database built by
the production store's packaged benchmark migrations and
`benchmark-traces-schema` over one read-only connection through the shared
schema-inspection core, parameterized by the benchmark lineage version and
the closed ADR-0022 expected-table set, with the fixed corrective actions.
`DiagnoseProject` orders each new check immediately after its
artifact-index counterpart. Unit, integration, and acceptance tests cover
the widened configuration evidence, the passing post-init report order, the
missing-database, newer-schema, and missing-table failures, read-only
inspection, and the independence of the two lineages' version disciplines.
Timestamps, lifecycle, retention, retry, recovery, report, and CLI behavior
remain future slices.

ADR-0026 now fixes the production runner adapter for the canonical
user-prompt-only run specification against the unchanged runner port.
`OpenAiCompatibleUserPromptOnlyRunner` issues exactly one blocking
non-streaming JSON POST per invocation to the fixed `/v1/chat/completions`
path under one explicitly supplied frozen endpoint configuration — base URL,
served-model identifier, and strict positive request timeout — reading no
YAML, environment, or CLI value. The closed run specification maps onto a
closed request-field set: the configured served-model identifier, the exact
single `user` message with no system message, greedy decoding as exactly
`temperature: 0`, `max_new_tokens` as `max_tokens`, thinking as
`chat_template_kwargs`, and explicit `stream: false`; the immutable
`unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` gains no request field because
binding the served model to that checkpoint is a deployment obligation the
protocol cannot prove. Response admission is closed at status 200, one
well-formed JSON object, an exact served-model echo, exactly one `assistant`
choice, and a `stop` or `length` finish reason; admitted string content
becomes verbatim output text and absent content becomes `None`, preserving
the executor's missing-, invalid-, and empty-output judgments. Each
invocation captures the four runtime-observation evidence unions — available
version evidence only for an exact `vllm-<version>-<hex>` fingerprint,
caller-observed monotonic milliseconds, only complete internally consistent
bound-respecting `usage` triples, and the admitted finish reason — while a
raising invocation records the closed failed-attempt quartet. Evidence is
exposed through one adapter-owned single-invocation slot taken exactly once;
the port signature is unchanged. All transport, timeout, decoding, and
admission failures re-raise one closed argument-free marker so no endpoint or
exception text propagates, and the single exchange crosses one injectable
transport callable so tests use in-memory doubles without network access.
Widening the port, text completions with local chat templates, streaming, a
third-party HTTP dependency, and an authentication surface are rejected;
YAML and CLI configuration are deferred with the CLI slices. The decision
adds no code: the adapter, its records, marker, transport seam, and tests are
the next slice, while suite orchestration, run-ID coordination, timestamps,
lifecycle, retention, report, and CLI behavior remain future slices.

The accepted production runner adapter is now implemented at the existing
seam. `OpenAiCompatibleUserPromptOnlyRunner` in
`smc.adapters.runners.openai_compatible_user_prompt_only_runner` satisfies
the unchanged runner port from one frozen explicit endpoint configuration,
builds the closed request-field set from the canonical run specification,
issues exactly one blocking non-streaming POST through one injectable
transport callable whose production default is the redirect-refusing
standard-library sender, and admits only the closed response shape,
returning verbatim string content or `None` so the executor keeps every
output judgment. Each invocation captures the four runtime-observation
evidence unions — fingerprint-derived version evidence, caller-observed
monotonic milliseconds, complete consistent bound-respecting usage triples,
and the admitted finish reason — and a raising invocation records the closed
failed-attempt quartet behind the one bare argument-free marker. Evidence
crosses the adapter-owned single-invocation slot taken exactly once. Unit
tests cover the exact request mapping, response admission and every breach,
evidence capture and unavailability mappings, take-once and overwrite slot
semantics, sanitized marker discipline, executor integration, and endpoint
configuration validation; an acceptance test drives the executor and adapter
through in-memory transports into attempts, observations, and the stored
SQLite trace set without network access. Suite orchestration, run-ID
coordination, YAML and CLI configuration, authentication, timestamps,
lifecycle, retention, report, and CLI behavior remain future slices.

ADR-0027 now fixes the application-level orchestration that executes one
complete benchmark suite under the `user_prompt_only` baseline.
`UserPromptOnlySuiteExecutionCoordinator` is constructed from one
evidence-taking runner and the existing build-and-store coordinator, builds
its own executor around that same runner instance, and owns the three
deterministic preparers, so the ADR-0026 invoke-then-take discipline always
runs against one adapter. Its single operation accepts one explicit
`run_id`, one successful loader result, and one explicitly supplied runner
configuration, reading no YAML, environment, or CLI value. It refuses,
before any invocation, a run ID the version 1 trace contract would refuse —
returning the existing closed `invalid_run_id` evidence under one shared
rule — and returns a decoding failure unchanged by identity. Tasks execute
sequentially in canonical suite order through the unchanged preparers and
executor; evidence is taken exactly once immediately after each
boundary-crossing attempt through a new application port,
`UserPromptOnlyEvidenceTakingRunnerPort`, which extends the unchanged runner
port with a structural four-union evidence result the production adapter
already satisfies. A task whose chain cannot produce a boundary-crossing
attempt stops the suite: pass-through failures return unchanged, while the
new closed `canonical_user_prompt_only_suite_execution` version 1 failure —
format identity, failed outcome, closed reason, stable task ID — covers
exactly `missing_invocation_evidence` and
`incompatible_invocation_evidence`. Sanitized invocation failures remain
valid attempts and the suite continues. The completed attempt and
observation sets are constructed from the exact per-task objects, and the
observation set reaches the existing build-and-store coordinator unchanged
by identity with the explicit `run_id`, which binds to evidence only at
trace construction; the storage result returns unchanged. Wrapping upstream
failures, continuing after a chain break, widening the runner port,
declaring the take on the runner port, parallel execution, orchestration-
generated run IDs, and post-hoc-only run-ID validation are rejected. The
decision adds no code: the coordinator, port, failure contract, shared
run-ID rule, and tests are the next slice, while YAML and CLI
configuration, authentication, timestamps, lifecycle, retention, report,
and CLI behavior remain future slices.

The accepted suite execution orchestration is now implemented at the
existing seams. `UserPromptOnlySuiteExecutionCoordinator` in
`smc.application.execute_user_prompt_only_suite` is constructed from one
evidence-taking runner and the existing build-and-store coordinator,
builds its own executor around that same runner instance, and owns the
three deterministic preparers. The new application port
`UserPromptOnlyEvidenceTakingRunnerPort` extends the unchanged runner port
with `take_invocation_evidence()` returning a structural four-union
evidence protocol the ADR-0026 adapter satisfies without change. The
coordinator refuses, before any invocation, a run ID the version 1 trace
contract would refuse — through the promoted shared
`USER_PROMPT_ONLY_RUN_ID_PATTERN` rule — returning the existing closed
`invalid_run_id` evidence, and returns a decoding failure unchanged by
identity. Tasks execute sequentially in canonical suite order; evidence is
taken exactly once immediately after each boundary-crossing attempt, and
pass-through failures stop the suite unchanged before any later
invocation. The new closed `canonical_user_prompt_only_suite_execution`
version 1 failure covers exactly a raising evidence take
(`missing_invocation_evidence`) and evidence the observation contract
refuses (`incompatible_invocation_evidence`), carrying only the format
identity, failed outcome, closed reason, and stable task ID. Sanitized
invocation failures remain valid attempts and the suite continues into
one mixed stored trace set. The completed observation set reaches the
build-and-store coordinator unchanged by identity with the explicit
`run_id`, and its result returns unchanged. Unit tests cover sequential
invoke-then-take ordering, evidence identity preservation into stored
observations, early run-ID refusal, decoding and unsupported-configuration
pass-through without invocation, the continuing sanitized-failure path,
both closed evidence failures without storage access, storage-conflict
pass-through, and the closed immutable failure contract; an acceptance
test drives the production runner adapter through in-memory transports
and the SQLite store into a stored and re-read mixed suite run without
network access. YAML and CLI configuration, authentication, timestamps,
lifecycle, retention, report, and CLI behavior remain future slices.

ADR-0028 now fixes the YAML configuration surface, composition wiring, and
CLI behavior for one production benchmark suite run under the
`user_prompt_only` baseline. `SmcConfig` gains one top-level `benchmark`
section whose single `runner` field is the adapter's own frozen
`OpenAiCompatibleRunnerEndpointConfiguration`, so the loaded value is
validated by exactly the adapter's closed rules and a violation fails closed
as `ConfigurationError`; the defaults — `http://localhost:8000`,
`unsloth/Qwen3.8-27B-NVFP4`, and a one-hour `request_timeout_ms` — keep
configuration `schema_version` 1 and every existing file valid, the rendered
default configuration emits the keys, and no project-root resolution touches
them. The composition root gains two builders: one returning the existing
explicit-path suite loader, and `build_user_prompt_only_benchmark_run`,
which loads `.smc/config.yaml`, fail-closes before any model work with the
new closed `missing_benchmark_trace_database` precondition when the resolved
benchmark trace database file does not exist, and constructs the production
runner from the loaded record, the trace store from the resolved path, and
the existing storage, build-and-store, and suite-execution coordinators
around one runner instance, with one injectable transport parameter as the
accepted no-network test seam. The CLI gains `smc benchmark run` with a
repository-root argument, a required verbatim `--run-id`, a required
`--suite` path resolved against the repository root when relative, and the
existing `--format` writer; the canonical
`QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION` is the only runner
configuration the CLI supplies. `ExitCode` gains exactly
`BENCHMARK_RUN_FAILURE = 5`: a stored trace set exits 0 with the run ID,
suite path, and task-trace count, while every closed non-stored outcome —
load, decoding, preparation, run-specification, suite-execution,
trace-construction, storage, and the precondition — exits 5 with a payload
naming only the closed contract identity, outcome, reason, and identifiers
the evidence already carries; `ConfigurationError` keeps exit 2, unexpected
exceptions keep exit 1 with `--debug` re-raise, and no exception text,
endpoint value, document bytes, prompt, or model output crosses the
boundary. Endpoint values as CLI flags or environment variables, reusing the
Phase 6 `llm` sketch, placing endpoint fields under `storage`, duplicating
the adapter's validation in the configuration model, CLI run-ID generation,
CLI-configurable checkpoint or generation values, database initialization
inside the run command, per-outcome exit codes, and unsanitized failure
output are rejected. The decision adds no code: the configuration section,
precondition error, builders, CLI command, exit code, payload mappings, and
their tests are the next slice, while `smc benchmark report`,
authentication, timestamps, lifecycle, retention, human scoring, and report
generation remain future slices.

The accepted benchmark run configuration and CLI are now implemented at the
existing seams. `SmcConfig` carries the top-level `benchmark` section whose
`runner` field is the adapter's frozen
`OpenAiCompatibleRunnerEndpointConfiguration` with the accepted defaults, the
rendered default configuration emits the three keys, and invalid, partial,
or unknown-key runner mappings fail closed as `ConfigurationError` under
configuration `schema_version` 1. The composition root exposes the
explicit-path suite-loader builder and
`build_user_prompt_only_benchmark_run`, which loads `.smc/config.yaml`,
raises the closed `BenchmarkRunPreconditionError`
(`missing_benchmark_trace_database`, corrective action `smc init`) when the
resolved benchmark trace database file does not exist, and composes the
production runner from the loaded record — with the injectable transport
parameter defaulting to the production sender as the no-network test seam —
the SQLite trace store from the resolved path, and the existing storage,
build-and-store, and suite-execution coordinators around one runner
instance. `smc benchmark run` takes the repository-root argument, required
verbatim `--run-id`, required `--suite` resolved against the repository
root when relative, and `--format`; it supplies exactly the canonical
`QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION`, reports a stored
run at exit 0 with run ID, suite path, and task-trace count, and maps every
closed non-stored outcome onto the new `BENCHMARK_RUN_FAILURE = 5` exit
code with a sanitized payload carrying only the closed contract identity
name, outcome, reason, and the run, task, and suite-path identifiers the
evidence already carries; `ConfigurationError` keeps exit 2 and unexpected
exceptions keep exit 1 with `--debug` re-raise. Unit tests cover the
endpoint defaults, explicit values, default-configuration round-trip, and
fail-closed rejection of invalid, partial, and unknown-key runner mappings;
acceptance tests drive the complete command through injected in-memory
transports into a stored and re-read SQLite run and cover the invalid-run-ID,
missing-suite, noncanonical-suite, missing-database-precondition, and
unconfigured-workspace outcomes without network access. `smc benchmark
report`, authentication, timestamps, lifecycle, retention, human scoring,
and report generation remain future slices.

ADR-0029 now fixes the version 1 human scoring sheet for one stored
`user_prompt_only` run. The exact
`canonical_user_prompt_only_human_scoring_sheet_json` version 1 UTF-8 document
projects the run ID, suite ID, baseline, exact pinned model repository and
40-hex weights revision, and one canonical item per stored trace. Every item
repeats its `(run_id, task_id)` trace identity and carries the task category,
exact prompt, repository version, complete expected evidence, exact successful
output or sanitized invocation-failure reason, and six ordered rubric slots —
task understanding, selected files, selected patterns, rule compliance, plan
feasibility, and risk awareness — initialized to JSON `null` and admitting
only strict integers from 0 through 4 when a human edits them. Runtime evidence,
source paths, internal contract identities, fixed invocation details, storage
details, totals, reviewer metadata, timestamps, notes, and report state are
omitted. A read-only application coordinator validates the explicit run ID by
the shared trace rule, performs exactly one existing storage-coordinator
lookup, passes its closed lookup failures through unchanged, and projects a
found trace set. The composition builder uses only the configured existing
benchmark trace database and no runner or network; a missing file fails with
the closed `missing_benchmark_trace_database` precondition. `smc benchmark
scoring-sheet [PATH] --run-id RUN_ID` writes the exact pretty-printed document
to stdout at exit 0, while closed failures use the new
`BENCHMARK_SCORING_SHEET_FAILURE = 6`. Human rubric values remain independent
of automated retrieval observations, exact ratio scores, and aggregations.
The decision adds no code: the document model and deterministic projection,
read-only coordinator and composition, CLI command, exit code, fixtures, and
tests are the next slice. Authentication, scorer identity, timestamps,
lifecycle, retention, completed-sheet ingestion and persistence, aggregation,
correction time, and report generation remain future slices.

The accepted human scoring sheet is now implemented at the existing read seam.
`canonical_user_prompt_only_human_scoring_sheet_json` version 1 validates one
complete canonical trace set and deterministically emits the exact pretty
UTF-8/LF document with the pinned `unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`, complete task review evidence,
the exact successful output or sanitized invocation-failure reason, explicit
per-item `(run_id, task_id)`, and six null score slots. The strict rubric model
admits only null or integer 0–4 values. `UserPromptOnlyHumanScoringSheetProducer`
validates the run ID with the shared trace rule before access, performs exactly
one existing storage-coordinator lookup, passes closed not-found and storage
failures through unchanged, and preserves found evidence by identity. The
composition root constructs only that producer and the configured SQLite trace
store after the non-creating existing-file precondition; it constructs no
runner. `smc benchmark scoring-sheet [PATH] --run-id RUN_ID` writes exact sheet
text to stdout at exit 0, maps closed production and lookup outcomes plus the
missing-database precondition to `BENCHMARK_SCORING_SHEET_FAILURE = 6`, retains
configuration exit 2 and unexpected exit 1 with debug re-raise, and never emits
a partial sheet on failure. Unit and acceptance tests cover exact fixture
bytes, omitted evidence, score bounds, canonical validation, lookup identity
and closure, invalid-ID refusal, CLI success, sanitized failures, and the
non-creating database precondition without network access. Authentication,
scorer identity, timestamps, lifecycle, retention, completed-sheet ingestion
and persistence, aggregation, correction time, and report generation remain
future slices.

ADR-0030 now fixes version 1 ingestion of one completed human-edited
`user_prompt_only` scoring sheet. The in-memory decoder accepts only the exact
ADR-0029 UTF-8 bytes: no BOM, strict UTF-8, one JSON value, no duplicate object
keys, the supported document identity and closed schema, and byte equality after
deterministic two-space-indented re-encoding. Its closed failures retain no input or
canonical replacement bytes. Null remains valid editable-sheet syntax, while a
completed sheet requires strict integer 0-through-4 values in all six rubric slots
for every task. After decoding, one existing read-only lookup by the validated root
run ID supplies the authoritative trace set; lookup failures pass through unchanged.
Bindings fail closed, in fixed precedence, as foreign, duplicate, missing, or
reordered, then every non-score field must equal the exact stored-trace projection,
including the immutable `unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. Success retains the submitted bytes,
the found trace set by identity, and canonical task-keyed human scores. Failure
evidence exposes no document content, task IDs, scores, paths, storage detail, or
exception text. The decision adds no code: the decoder, completed-sheet and
ingestion-result contracts, coordinator, and tests are the next slice. Filesystem
loading, CLI behavior, authentication, scorer identity, timestamps, lifecycle,
retention, persistence, aggregation, correction time, report generation, and every
combination with automated retrieval scoring remain future slices.

The accepted completed human scoring sheet ingestion is now implemented at the
existing in-memory and stored-trace lookup seams. The deterministic decoder rejects
a BOM, malformed UTF-8 or JSON, duplicate keys, unsupported identity, closed-schema
violations, and any byte representation other than the exact ADR-0029 two-space/LF
form; its failure models contain no submitted bytes, replacement bytes, or parsed
content. Canonical blank and edited sheets decode, after which
`UserPromptOnlyHumanScoringSheetIngestor` performs exactly one existing lookup by
the validated root run ID. It applies the accepted foreign, duplicate, missing, and
reordered task-binding precedence, compares the complete non-score projection with
the found immutable trace set — including the exact
`unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` — and rejects any remaining null as
`incomplete_scores`. Success retains the exact submitted bytes, the found trace set
by identity, and one canonical task-keyed record of six strict integer 0-through-4
human scores. Unit tests cover every decoding class, null and invalid score handling,
binding precedence, copied-evidence mismatches, sanitized failures, and lookup
pass-through; an acceptance test verifies completed ingestion against a temporary
SQLite trace database without network access. Filesystem loading, CLI behavior,
authentication, scorer identity, timestamps, lifecycle, retention, persistence,
aggregation, correction time, report generation, and every combination with
automated retrieval scoring remain future slices.

ADR-0031 now fixes version 1 persistence of one accepted completed human scoring
sheet per immutable stored `user_prompt_only` run. The run ID is the sole identity
and owner; the exact accepted canonical submitted bytes are the authoritative stored
representation in a separate immutable document row foreign-keyed to the trace-set
row. Create re-verifies the supplied accepted value against authoritative stored
trace evidence, inserts once, treats exact stored-byte equality as idempotent, and
rejects different valid content as `already_exists` without replacement. Every
occupied create and get re-ingests stored bytes against the immutable trace set;
corrupt, noncanonical, incomplete, source-mismatched, or run-mismatched evidence
fails closed as `invalid_stored_evidence`, while operational failures remain
`storage_unavailable` and supplied evidence no longer matching the stored owner is
`invalid_source_evidence`. Benchmark migration version 2 adds only the strict BLOB
document table, ADR-0024 packaging gains its explicit resource, and ADR-0025
diagnostics advance mechanically to the new exact schema version and expected table
without new configuration, database, initializer, check name, or CLI surface. The
decision adds no code: the result contract, raw document port, coordinator, SQLite
adapter, migration, packaging and diagnostics updates, and unit, integration, and
acceptance tests are the next slice. Authentication, scorer identity, timestamps,
lifecycle, retention, aggregation, correction time, report generation, and every
combination with automated retrieval scoring remain future slices.

The accepted completed human scoring sheet persistence is now implemented at the
existing benchmark database and stored-trace seams. The closed
`canonical_user_prompt_only_completed_human_scoring_sheet_storage` version 1 result
contract, raw document port, and application coordinator re-ingest supplied and
stored exact bytes against authoritative trace evidence, preserve the exact supplied
accepted object on fresh and byte-idempotent creates, reject different valid content
without replacement, reconstruct accepted evidence on get, and map corrupt,
run-mismatched, invalid-source, absent, and operational cases onto sanitized closed
results. The production SQLite adapter issues only immutable inserts and single-row
reads, enables foreign keys on its write connections, and stores exact BLOB bytes in
the version 2 table foreign-keyed to `user_prompt_only_trace_sets`. The packaged
benchmark migration lineage, wheel force-includes, supported schema version,
expected-table diagnostics, and existing migration guard tests now include version
2 without adding a database path, configuration field, initializer, diagnostic check
name, or CLI surface. Unit tests cover verification, create/get, exact-byte
idempotency, conflicts, corruption, run mismatch, closure, and sanitized markers;
integration tests cover the strict schema, foreign key, exact bytes, immutability,
absence, and operational failures; an acceptance test persists and reconstructs a
completed sheet through a temporary SQLite database without network access.
Authentication, scorer identity, timestamps, lifecycle, retention, aggregation,
correction time, report generation, and every combination with automated retrieval
scoring remain future slices.

ADR-0032 now fixes version 1 submission of one explicitly supplied completed human
scoring sheet through the accepted ingestion and persistence seams. The new loader
accepts one absolute explicit path, follows an explicitly selected symlink to a regular
file, reads once with a fixed 64 MiB bound, and compares path and open-file mode, device,
inode, size, and modification evidence before and after the read. Missing, non-regular,
inaccessible, changed, and oversized inputs fail closed without retaining bytes, resolved
targets, host details, or review content; a stable read preserves the existing sanitized
decoder result unchanged. A narrow submission coordinator passes loader and decoder
failures through, ingests exact bytes through ADR-0030, and passes the accepted completed
sheet unchanged to ADR-0031 storage, preserving its write-time re-verification,
exact-byte idempotency, immutable `already_exists` conflict, and sanitized storage
outcomes. The composition root uses the existing configured database and requires its
file before reading the sheet, without initializing, migrating, or diagnosing it.
`smc benchmark submit-scoring-sheet [PATH] --sheet SHEET_FILE [--format human|json]`
resolves a relative sheet path against the repository root, reports only closed evidence
plus the explicit sheet path, and assigns all closed submission failures to
`BENCHMARK_SCORING_SHEET_SUBMISSION_FAILURE = 7`; configuration and unexpected failures
retain exit codes 2 and 1. The decision adds no code, schema, migration, configuration,
diagnostic, authentication, scorer metadata, timestamp, lifecycle, retention,
aggregation, correction time, report, or connection to automated retrieval scoring. The
loader contract and adapter, submission coordinator, composition, CLI command, and unit,
integration, and acceptance tests are the next slice.

The accepted completed human scoring sheet submission is now implemented without
widening the decoding, ingestion, persistence, database, configuration, or diagnostics
interfaces. The
`canonical_user_prompt_only_completed_human_scoring_sheet_json_loader` version 1 result
contract and explicit-path filesystem adapter enforce the fixed 64 MiB bound, follow an
explicit symlink only to a stable regular file, compare path and open-file identity around
one binary read, preserve the existing decoder result, and return closed missing,
non-regular, inaccessible, changed, or oversized evidence without bytes, resolved targets,
or host details. The submission coordinator passes filesystem and decoder failures through
unchanged, delegates exact bytes to the existing ingestor, and passes its accepted completed
sheet unchanged to the existing storage coordinator, retaining the mandatory second
authoritative-trace verification, exact-byte idempotency, and immutable conflict refusal.
The composition root checks only the existing configured benchmark database file and
constructs both existing SQLite stores over it without initialization, migration,
diagnostics, runner construction, or network access. `smc benchmark submit-scoring-sheet`
resolves relative `--sheet` paths against the repository root, reports stored run and task
counts or sanitized closed failure evidence through the existing output writer, and uses
exit code 7 for every closed submission failure while preserving exit codes 2 and 1 for
configuration and unexpected failures. Unit tests cover the loader race/size/path contract,
sanitized evidence, coordinator pass-through, idempotency, and conflict; integration and
acceptance tests submit temporary files through temporary SQLite databases, re-read exact
stored bytes, and cover relative paths, repeats, immutable conflicts, missing and malformed
files, and the database-first precondition without model execution or network access.
Authentication, scorer identity, timestamps, lifecycle, retention, aggregation, correction
time, report generation, and every combination with automated retrieval scoring remain
future slices.

ADR-0033 now fixes the version 1 human-only scoring report for one explicitly identified
persisted completed `user_prompt_only` human scoring sheet. The explicit run ID receives
one existing completed-sheet storage lookup, whose reconstructed accepted sheet and
authoritative immutable trace source remain the sole evidence. The deterministic report
presents run, suite, baseline, exact pinned model repository and 40-hex weights revision,
and one canonical task entry containing category plus the six ordered strict integer human
rubric scores. It deliberately contains no total, average, ratio, percentage, threshold,
pass/fail judgment, comparison, or other aggregate evidence, so human-score aggregation
remains a separate future decision rather than a prerequisite for meaningful per-task
reporting. The composition root uses the existing configured schema-version-2 benchmark
database read-only and retains its non-creating precondition. `smc benchmark report [PATH]
--run-id RUN_ID [--format human|json]` emits deterministic sanitized output, uses the new
`BENCHMARK_HUMAN_SCORING_REPORT_FAILURE = 8` for every closed report failure, and never
loads or combines automated retrieval evidence. The decision adds no code: the report
model, coordinator, composition, CLI, and unit and acceptance tests are the next slice.
Authentication, scorer identity, timestamps, lifecycle, retention, correction and
replacement behavior, correction time, human-score aggregation, stored reports, and all
automated retrieval combinations remain future slices.

The accepted human-only scoring report is now implemented as a read-only projection over
the existing completed-sheet storage seam. The frozen
`canonical_user_prompt_only_human_scoring_report` version 1 model retains the exact
reconstructed completed sheet and each canonical source task-score record by identity,
and presents run, suite, `user_prompt_only` baseline, the exact pinned
`unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`, task category, and the six ordered rubric
integers without totals, averages, ratios, thresholds, or other aggregate evidence. The
producer validates the explicit run ID before access, performs one existing
completed-sheet lookup, passes absent and storage failures through unchanged, and never
loads automated retrieval evidence. The composition root uses both existing SQLite stores
over the configured database after the non-creating existing-file precondition, with no
schema, migration, configuration, diagnostics, runner, or network change.
`smc benchmark report [PATH] --run-id RUN_ID [--format human|json]` emits deterministic
per-task human or compact sorted-key JSON output, maps every closed report failure to exit
code 8, and sanitizes configuration, precondition, storage, and unexpected failures
without partial scores or sensitive review evidence. Unit tests cover source identity,
canonical order, exact checkpoint, aggregate omission, invalid-ID refusal, lookup
pass-through, and invariant validation; integration and acceptance tests read temporary
SQLite evidence and cover both success representations, sanitized absence, and the
non-creating database precondition without model execution or network access.
Authentication, scorer identity, timestamps, lifecycle, retention, correction and
replacement behavior, correction time, human-score aggregation, stored reports, and all
automated retrieval combinations remain future slices.

ADR-0034 now fixes version 1 exact human-score aggregation for one explicitly identified
persisted completed `user_prompt_only` human scoring sheet. The exact reconstructed sheet
returned by one existing storage lookup is the sole authority and is retained by identity.
Six rubric aggregates follow the established rubric order; each is the unreduced exact
integer pair of earned-score sum over `4 × task_count`. One cross-rubric aggregate is the
sum of those earned scores over `24 × task_count`. No division, floating point, rounding,
percentage, fraction reduction, task omission, weighting, threshold, judgment, or
comparison is admitted. This gives every task equal weight within a rubric and every
rubric equal weight across rubrics while preserving task count in every denominator. The
new `smc benchmark aggregate-human-scores [PATH] --run-id RUN_ID [--format human|json]`
command presents this evidence independently, with closed failures assigned to
`BENCHMARK_HUMAN_SCORE_AGGREGATION_FAILURE = 9`; it does not modify or emit
`canonical_user_prompt_only_human_scoring_report` version 1. The existing configured
schema-version-2 benchmark database, storage coordinators, diagnostics, and non-creating
composition precondition are sufficient. The decision adds no code: the domain model,
coordinator, composition, CLI, and unit, integration, and acceptance tests are the next
slice. Authentication, scorer identity, timestamps, lifecycle, retention, correction and
replacement behavior, correction time, thresholds, pass/fail judgments, run comparisons,
report inclusion, stored aggregations, and every automated retrieval combination remain
future decisions.

The accepted exact human-score aggregation is now implemented as an independent read-only
projection over the completed-sheet storage seam. The frozen
`canonical_user_prompt_only_human_score_aggregation` version 1 model retains the exact
reconstructed completed sheet by identity, validates the run, suite, baseline, immutable
`unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`, strict positive task count, fixed rubric
order, all six score sums over unreduced `4 × task_count` denominators, and the exact
cross-rubric sum over `24 × task_count`. The producer validates the explicit run ID before
access, performs one existing completed-sheet lookup, and passes absent or closed storage
failures through unchanged. The composition root reuses the configured schema-version-2
benchmark database after its non-creating existing-file precondition. `smc benchmark
aggregate-human-scores [PATH] --run-id RUN_ID [--format human|json]` emits deterministic
exact pairs separately from ADR-0033's unchanged report and maps every closed aggregation
failure to exit code 9. Unit, integration, and acceptance tests cover exact sums,
task-count denominators, source identity, invariant rejection, lookup pass-through,
temporary SQLite reconstruction, both representations, sanitized absence and invalid ID,
and the non-creating precondition without model execution or network access.
Authentication, scorer identity, timestamps, lifecycle, retention, correction and
replacement behavior, correction time, thresholds, pass/fail judgments, run comparisons,
report inclusion, stored aggregations, and every automated retrieval combination remain
future decisions.

ADR-0035 now fixes version 1 exact human-score comparison for two explicitly identified
persisted completed `user_prompt_only` human scoring sheets. Caller-supplied distinct run
IDs retain ordered reference and candidate roles; the comparison calls the existing
ADR-0034 aggregator in that order and retains both exact aggregation objects by identity.
The runs are comparable only when their complete canonical source suites are equal, which
also fixes the same canonical task population and positive task count. Six rubric
comparisons follow the established order and one cross-rubric comparison follows them;
each retains both source earned/possible pairs and an unreduced signed ratio difference
whose numerator is candidate earned minus reference earned and whose denominator is the
shared possible score. No division, floating point, percentage, suite normalization,
task omission, threshold, pass/fail judgment, ranking, or statistical significance is
admitted. The separate `smc benchmark compare-human-scores [PATH]
--reference-run-id REFERENCE_RUN_ID --candidate-run-id CANDIDATE_RUN_ID [--format
human|json]` command will present deterministic sanitized comparison evidence under
`BENCHMARK_HUMAN_SCORE_COMPARISON_FAILURE = 10` without changing the ADR-0033 report or
ADR-0034 aggregation outputs. The existing configured schema-version-2 benchmark
database, storage coordinators, diagnostics, and non-creating composition precondition
are sufficient. The decision adds no code; its domain, coordinator, composition, CLI,
and unit, integration, and acceptance tests are the next slice. Authentication, scorer
identity, timestamps, lifecycle, retention, correction and replacement behavior,
correction time, thresholds, judgments, ranking, statistical significance, report
inclusion, stored comparisons, and every automated retrieval combination remain future
decisions.

The accepted exact human-score comparison is now implemented as an independent read-only
projection over two ADR-0034 aggregations. The frozen
`canonical_user_prompt_only_human_score_comparison` version 1 model preserves ordered
reference and candidate aggregation objects and every source rubric record by identity,
requires distinct run IDs and equal complete canonical source suites, validates the exact
`unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`, and enforces six canonical rubric
comparisons plus one cross-rubric comparison as exact signed candidate-minus-reference
numerators over shared unreduced possible-score denominators. The comparator validates
both IDs before access, performs reference then candidate aggregation with early closed
failure pass-through, and refuses different suites without partial evidence. The
composition root reuses the configured schema-version-2 benchmark database after its
non-creating existing-file precondition. `smc benchmark compare-human-scores [PATH]
--reference-run-id REFERENCE_RUN_ID --candidate-run-id CANDIDATE_RUN_ID [--format
human|json]` emits deterministic exact comparison evidence separately from the unchanged
ADR-0033 report and ADR-0034 aggregation commands, and maps every closed comparison
failure to exit code 10. Unit, integration, and acceptance tests cover role and lookup
precedence, source identity, exact positive and negative differences, same-suite
enforcement, invariant rejection, temporary SQLite reconstruction, both output
representations, sanitized failures, and the non-creating database precondition without
model execution or network access. Authentication, scorer identity, timestamps,
lifecycle, retention, correction and replacement behavior, correction time, thresholds,
pass/fail judgments, ranking, statistical significance, report inclusion, stored
comparisons, and every automated retrieval combination remain future decisions.

ADR-0036 now fixes a new version 1 human-score comparison report identity,
`canonical_user_prompt_only_human_score_comparison_report`, rather than changing the
one-run per-task report. Its sole authority is one exact ADR-0035 comparison retained
unchanged by identity; it performs no lookup, aggregation, suite comparison, task
pairing, or arithmetic. It presents ordered reference and candidate roles,
same-complete-suite comparability, shared task count, the exact checkpoint, six ordered
source ratio pairs and signed differences, and the cross-rubric source ratios and signed
difference. `smc benchmark report-human-score-comparison [PATH]
--reference-run-id REFERENCE_RUN_ID --candidate-run-id CANDIDATE_RUN_ID [--format
human|json]` will emit deterministic sanitized report output under
`BENCHMARK_HUMAN_SCORE_COMPARISON_REPORT_FAILURE = 11` without changing ADR-0033,
ADR-0034, or ADR-0035 outputs. Existing schema-version-2 storage and non-creating
composition remain sufficient. The decision adds no code; domain, producer,
composition, CLI, and test implementation is the next slice. Authentication, scorer
identity, timestamps, lifecycle, retention, correction and replacement behavior,
correction time, thresholds, judgments, ranking, statistical significance, stored
reports, and every automated retrieval combination remain future decisions.

The accepted human-score comparison report is now implemented as a thin versioned
read-only presentation over exactly one ADR-0035 comparison. The frozen report root
contains only its `canonical_user_prompt_only_human_score_comparison_report` version 1
identity and the exact source comparison retained by identity; validation rechecks the
complete comparison contract without copying or recalculating its ordered roles, source
suite, task count, exact `unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`, ratios, or signed differences. The
producer calls the comparator once and passes every closed failure through unchanged.
Composition reuses the configured schema-version-2 SQLite database and existing storage,
aggregation, and comparison seams behind a dedicated non-creating report precondition.
`smc benchmark report-human-score-comparison` emits nested compact sorted-key JSON or
deterministic human output, excludes retained aggregation and sheet evidence, sanitizes
failures without partial report data, and maps closed failures to exit code 11. Unit,
integration, and acceptance tests cover source identity and revalidation, failure
pass-through, temporary SQLite reconstruction, exact JSON and human representations,
sanitized absence, and the missing-database precondition without model execution or
network access. At completion of this slice, authentication and scorer identity were
still future decisions; ADR-0038, ADR-0039, Slice 33, and Slice 35 subsequently implemented
them. Timestamps, lifecycle, retention, correction behavior and time, thresholds,
judgments, ranking, statistical significance, stored reports, and every automated
retrieval combination remain future decisions.

ADR-0037 closed the human-scorer identity decision gate by rejecting forgeable scorer
labels and requiring authenticated-principal evidence first. ADR-0038 subsequently fixed
the issuer, namespace, proof-verification, and authenticated-submission boundary, and
ADR-0039 fixed the canonical durable scorer identity and immutable run-owned provenance.
Legacy version 1 sheets remain authoritative but unattributed; the separate authenticated
path now creates provenance atomically without changing legacy submission, reporting,
aggregation, comparison, or comparison-report contracts.

ADR-0038 now selects the smallest local authentication contract for authenticated human
scoring-sheet submission. One scorer-custodied opaque bearer proof is verified offline by
SHA-256 digest against one operator-custodied, workspace-configured local registry. A
unique match yields only canonical issuer and principal identifiers as in-memory
authenticated-principal evidence; proof bytes and paths, registry bytes and paths,
digests, rejected claims, adapter details, host details, and exceptions never enter stored
evidence or CLI output. A separate authenticated submission operation authenticates
first, binds one principal to the complete sheet and all six rubric judgments in memory,
and preserves every existing version 1 submission and output contract unchanged. At this
decision point, durable scorer identity, atomic provenance persistence, reporting
projection, provisioning, and lifecycle were deferred. Slice 33 implemented the domain
evidence, authentication port and local adapter, configuration and composition, separate
sanitized CLI command, and deterministic tests; ADR-0039 and Slice 35 subsequently
implemented identity and provenance.

The accepted local human-scorer authentication contract is now implemented at separate
domain, application-port, adapter, composition, and CLI seams. The local adapter performs
bounded stable reads, strict versioned registry decoding, SHA-256 proof digesting, and
constant-time unique matching, returning only canonical issuer and principal identifiers.
The authenticated coordinator verifies first and lazily constructs and invokes the
unchanged submission chain only after success, so authentication rejection or
unavailability cannot load a sheet or perform a completed-sheet write. Workspace
configuration resolves the default local registry path without provisioning it. `smc
benchmark submit-authenticated-scoring-sheet` preserves the existing submission command,
version 1 sheet bytes, and output contracts while adding sanitized authenticated success
and closed authentication failures under exit code 12; neither proof path nor principal
fields are emitted. Unit, integration, and acceptance tests use deterministic doubles,
temporary proof and registry inputs, and temporary SQLite databases with no model
execution or network access. ADR-0039 and Slice 35 subsequently added durable scorer
identity and atomic provenance persistence without changing this authentication contract.

ADR-0039 now fixes durable human scorer identity as the canonical issuer-and-principal
pair derived only from authenticated-principal evidence, and fixes one separate immutable
provenance document per completed-sheet run ID. Authenticated submission must create the
unchanged completed-sheet bytes and canonical provenance bytes atomically in the benchmark
SQLite database; exact repeated pairs are idempotent, while different or partially
occupied state conflicts without repair or post-hoc attribution. Migration version 3
adds only the run-keyed provenance document table with a restrictive foreign key to the
completed-sheet table. Existing unattributed sheets and all version 1 reporting,
aggregation, comparison, comparison-reporting, submission, and output contracts remain
valid and unchanged. Slice 35 implemented the domain document, joint persistence and
lookup ports, SQLite transaction and forward migration, packaging and diagnostics
updates, authenticated composition and CLI wiring, complete tests, and the separate
read-only provenance command exposing only canonical issuer and principal identity on
success.

Slice 35 now implements ADR-0039 end to end. Canonical human scorer identity is derived
only from authenticated-principal evidence, and one exact compact version 1 provenance
document binds that identity to the completed-sheet run ID. Packaged benchmark migration
version 3 adds the strict run-owned provenance table, diagnostics require the version 3
schema and exact table set, and authenticated submission now creates unchanged completed-
sheet bytes and provenance bytes in one SQLite transaction. Exact repeated pairs are
idempotent; different pairs and partially occupied state fail closed without repair, so a
legacy unattributed sheet cannot gain provenance later. Separate read-only provenance
lookup closes absence, corrupt or orphaned evidence, and storage unavailability without
leaking storage details. `smc benchmark report-scorer-provenance` exposes only the
versioned provenance and scorer identity under dedicated exit code 13. Legacy version 1
submission, scoring-sheet, reporting, aggregation, comparison, and comparison-reporting
contracts remain unchanged. Deterministic unit, temporary-SQLite integration, and CLI
acceptance tests exercise identity derivation, exact bytes, transaction rollback,
idempotency, conflicts, sanitized lookup, and output closure without model execution or
network access.

ADR-0040 now fixes proof custody and initial local-registry creation without turning SMC
into a credential generator or registry administrator. The human scorer creates and
retains one high-entropy opaque proof outside SMC; the workspace operator owns the issuer,
principal assignment, configured destination, and initialization invocation. SMC may
read the selected stable 32–4096-byte proof only to hash it while creating one exact
compact `local_human_scorer_authentication_registry` version 1 document containing one
issuer and one principal. Direct exclusive creation refuses every existing destination,
including symlinks and concurrent creation, without inspection, repair, or replacement.
Failures close into distinct invalid-input, unavailable, refused, and storage-failure
outcomes without emitting proof, digest, path, rejected identifier, filesystem, adapter,
or host evidence. Configuration remains schema version 1 with the existing registry path;
SQLite schema version 3 and all authentication, identity, provenance, submission, report,
and diagnostic contracts remain unchanged. Slice 36 added documentation only and
performed no model execution or network access.

Slice 37 now implements ADR-0040 end to end. The canonical initialization request and
sanitized result contracts, application coordinator, narrow argument-free port markers,
stable bounded proof read, SHA-256 digesting, exact canonical registry serialization,
non-following absence inspection, exclusive create and complete short-write loop, file
sync, successful close, and identity-checked best-effort rollback are present. Composition
preserves the destination's final path component and constructs no database or model
graph. `smc benchmark initialize-human-scorer-registry` emits deterministic sanitized
human or JSON output and uses exit code 14. Unit and acceptance coverage exercises the
filesystem, application, configuration, composition, CLI, failure-precedence, rollback,
and compatibility boundaries without model execution or real network access.

ADR-0041 records the Phase 5 completion audit and empirical gate. The completed
documentation tranche is:

1. **Slice 38 — Phase 5 empirical completion-gate decision**: distinguish completed
   local readiness from empirical phase completion and prohibit crossing into coding
   execution without four-baseline evidence.
2. **Slice 39 — Slice 37 and Phase 5 documentation reconciliation**: synchronize this
   roadmap, the project glossary, benchmark architecture, README status, and ADR-0040.

The decision-first baseline tranche and its first input-preparation implementations are
now complete:

1. **Slice 40 / ADR-0042 — AGENTS.md baseline input and evidence decision**: the only
   authority is a stable, nonsymlink, bounded repository-root `AGENTS.md` at the exact
   task revision; its future system message is paired with the unchanged user task.
2. **Slice 41 / ADR-0043 — manually selected files baseline authority decision**: one
   external canonical curator manifest binds ordered selections to the suite, tasks, and
   revisions; selected files are stable, confined, exact UTF-8 and bounded individually
   and in aggregate.
3. **Slice 42 / ADR-0044 — SMC context-packet baseline lineage decision**: the baseline
   consumes the exact successful within-budget Phase 4 `RenderedContextJson.text`, not
   the disconnected pre-aggregation `StoredContextPacket`, and retains its accounting
   lineage under the same task and repository revision.
4. **AGENTS.md input implementation**: the additive
   `canonical_agents_md_baseline_input_preparation` version 1 domain, read port,
   filesystem adapter, deterministic application service, and unit/integration/acceptance
   coverage are complete.
5. **Manual-files input implementation**: the canonical manifest decoder and bounded
   explicit-path loader, confined ordered file reader,
   `canonical_manually_selected_files_baseline_input_preparation` version 1 contract,
   deterministic JSON projection, and unit/integration/acceptance coverage are complete.
6. **SMC JSON input implementation**: the additive
   `canonical_smc_context_baseline_input_preparation` version 1 contract and deterministic
   seam accept only an identity-preserved within-budget Phase 4 JSON accounting result
   whose task and repository revision match, with unit and acceptance coverage.
7. **Contextual run-specification implementation**: the additive
   `canonical_contextual_baseline_run_specification` version 1 contract preserves each
   B–D preparation lineage, the exact pinned checkpoint and generation configuration,
   and exactly one system-context message followed by the unchanged user task, with unit
   and acceptance coverage.
8. **SMC context-plan implementation**: the canonical version 1 plan document and exact
   decoder, stable bounded explicit-path loader, whole-suite/task/revision reconciliation,
   completed-scan repository binding, and composition into the unchanged Phase 4 JSON use
   case are complete with unit, integration, and acceptance coverage.
9. **ADR-0045 and contextual runner implementation**: an additive sibling runner port,
   response, evidence-taking capability, and OpenAI-compatible adapter preserve the exact
   system-then-user messages while reusing the closed endpoint, admission, evidence-slot,
   and sanitized-failure semantics without changing `user_prompt_only`.
10. **ADR-0046 and contextual invocation-result implementation**: one shared additive B–D
    result and executor preserve the exact contextual specification, output, and closed
    failure reason without entering or widening user-prompt-only evidence.
11. **ADR-0047 and contextual runtime-evidence implementation**: additive task attempts,
    attempt sets, runtime observations, and observation sets retain complete B–D source
    continuity and exact taken runtime evidence in canonical suite order.
12. **ADR-0048 and contextual suite-orchestration implementation**: one sequential B–D
    coordinator uses a task-input preparation seam, takes invocation evidence immediately,
    stops on broken chains, and returns one complete canonical observation set.
13. **Contextual in-memory trace implementation**: additive contextual traces and trace
    sets bind an explicit run ID to every exact attempt/observation, require one homogeneous
    derived B–D baseline, and reject incomplete or disconnected evidence.
14. **ADR-0049 contextual trace JSON implementation**: three baseline-specific canonical
    UTF-8/LF documents preserve the common suite, invocation, and runtime evidence plus each
    mandatory B/C/D input lineage. Baseline-bound decoders retain exact accepted bytes and a
    typed immutable evidence projection, omit operational loader paths, reject noncanonical
    inputs, and return only sanitized terminal failures.
15. **ADR-0050 contextual trace persistence decision**: benchmark SQLite schema version 4
    adds one immutable two-column document table per B/C/D identity. A byte-document port
    and application-owned codec boundary preserve typed decoded evidence, baseline/run
    continuity, immutable conflicts, and sanitized failures without reconstructing loaders.
16. **Contextual trace persistence implementation**: packaged migration 4, the closed
    diagnostics table set, one fixed-table exact-byte SQLite adapter, and application-owned
    storage coordination now provide immutable create/get semantics for B/C/D. Reads return
    typed decoded evidence; conflicts never replace rows; failures expose no stored content.
17. **ADR-0051 contextual benchmark CLI decision**: additive `benchmark run-contextual`
    owns B–D through explicit baseline-specific local inputs, current-checkout continuity,
    unchanged exit codes, path-free sanitized output, and no widening of `benchmark run`.
18. **Contextual benchmark CLI implementation**: one pre-validating execute/build/store
    coordinator, three bound preparation providers, production manual and SMC composition,
    and the additive path-free command now make B-D locally runnable without checkout or
    legacy-command ownership.
19. **ADR-0052 contextual human-scoring and provenance decision**: one new baseline-aware
    sheet lineage retains task and model-result evidence from exact decoded B-D traces,
    while authenticated-only submission atomically creates immutable completed bytes and
    baseline/run-owned scorer provenance in additive schema version 5.
20. **Contextual human-scoring and provenance implementation**: strict editable-sheet
    projection and ingestion, stable bounded loading, atomic schema-5 persistence, existing
    local authentication, verified provenance lookup, composition, and additive path-safe
    CLI commands now make B-D human judgments locally durable and attributable.
21. **ADR-0053 contextual score reporting and cross-baseline comparison decision**:
    contextual reports and aggregations are additive baseline/run-owned read-only
    projections; ordered comparison sources may share a run ID across distinct baseline
    namespaces but must prove the same complete suite, pinned checkpoint, task order/count,
    rubric order, and exact denominators. The unchanged user-prompt-only aggregation remains
    authoritative when selected as one source, and provenance stays separate.
22. **Contextual reporting and cross-baseline comparison implementation**: score-only B-D
    reports, exact unreduced B-D aggregations, ordered four-baseline comparison, deterministic
    comparison reporting, production composition, sanitized CLI commands, and unit and
    acceptance coverage are complete without schema, model, network, or legacy-contract
    changes.

Local Phase 5 report, aggregation, and comparison ownership now covers all four baselines.
Existing version 1 `user_prompt_only` evidence remains closed and unchanged throughout.
Automated measurement reporting is now also available through `benchmark report-metrics`
and `benchmark compare-metrics`: stored runtime observations, context bytes, separately
identified SMC token estimates, and available exact retrieval ratios are projected without
model calls or human-score dependencies. Comparison checks the complete suite and reports
unavailable measurements explicitly. The document canonicalization utility and
[`first benchmark guide`](14-first-benchmark.md) support preparing the experiment locally.
These additions do not measure human correction time or irrelevant-context reduction,
and do not evaluate or open the empirical gate.
The remaining Phase 5 gate is empirical execution under explicit model/network authority
and the already documented real-work inputs; this work does not grant that authority.

The 2026-09-07 user request authorizes selected source/instruction transmission from the
named Solar checkout to its Qwen endpoint. Offline `benchmark preflight` now reuses all
four production preparations and checks repeated message hashes before model calls. Three
assistant-authored pilot tasks and explicit manual/SMC drafts are available; all 15 distinct
paths were verified as tracked. Exact legacy tokenizer provisioning and revised pilot
budgets resolved the initial D blockers. All 24 A–D preparation checks now pass with
identical messages across two repetitions; budget failures include numeric diagnostics.
The subsequent technical pilot completed 24 actual attempts: 20 answers and four timeouts,
with all six B answers emitting unavailable-tool markup. Two separate 360-second timeout
diagnostics completed. Assistant-reviewed C selections remain explicitly non-human-curated.
A 24-task expansion across all eleven categories now passes 192 offline preparation checks;
no expansion generations or human scores have been collected. See
[pilot results](22-solar-technical-pilot-results.md) and
[the pilot workflow](20-benchmark-preflight-and-pilot.md).

Empirical acceptance still needs an accepted real-work suite, human-curated
manual selections, attributable human measurements and broader comparable runs with verified
serving provenance. Registry or credential lifecycle,
scorer profiles, immutable-evidence mutation, thresholds, judgments, rankings, and
statistical significance remain excluded.

Commands:

```bash
smc benchmark run
smc benchmark run-contextual
smc benchmark scoring-sheet-contextual
smc benchmark submit-authenticated-scoring-sheet-contextual
smc benchmark report-scorer-provenance-contextual
smc benchmark report-human-scores-contextual
smc benchmark aggregate-human-scores-contextual
smc benchmark compare-human-scores-cross-baseline
smc benchmark report-human-score-comparison-cross-baseline
smc benchmark report
```

Decision gate:

Do not claim empirical value or enable autonomous coding by default unless Phase 5
demonstrates value. [ADR-0054](adr/ADR-0054-experimental-controlled-execution.md), following
the user's request to continue implementation, permits experimental execution development
before that acceptance. Source application remains disabled by default and requires an
explicit command.

## Phase 6 — LLM integration

An initial additive read-only `smc plan` path is implemented: fingerprint-checked source
excerpts, symbol-grounded lexical selection, root and ancestor-directory instructions
scoped to selected source paths, live Qwen chat
tokenization, bounded generation, explicit failures, offline preparation, and durable UTF-8
output. It is independent of canonical benchmark lineages and introduces no coding
execution. Structured answer-schema and exact source-citation validation are implemented,
with at most one missing-evidence follow-up, per-round evidence and token accounting,
and an explicit one-round CLI option. Live planning now integrates applicable knowledge,
approved-pattern selection, scoped referenced instructions, hybrid lexical/graph retrieval
with optional semantic/reranker services, a single opt-in answer repair, and durable runtime
sessions. vLLM receives a structured output schema; prose nonblank checks remain local to
avoid constrained-decoder substring-regex incompatibility. The empirical Phase 5 gate
remains open. See
[the planning guide](15-read-only-planning.md).

Deliverables:

- vLLM adapter
- structured prompt
- plan-only mode
- output schema validation
- retry policy

Command:

```bash
smc plan "task"
```

Exit criteria:

- model produces grounded plan referencing supplied evidence
- no unrestricted tools
- failures are observable

## Phase 7 — Tool Governor

The task-local registry, phase visibility, call/failure/time/output limits, identical and
alternating loop detection, and bounded repository tools are implemented. Planning source
search passes through the governor. Additional tools are callable through `smc tools`, and
operator-bound MCP read tools use pinned HTTP JSON transport. The planner does not expose
an unrestricted model tool loop. See [remaining implementation](16-remaining-implementation.md)
for the implemented scope and external dependencies.

Deliverables:

- tool registry
- phase policies
- read-only tools
- call limits
- loop detection
- MCP adapters behind governor

Exit criteria:

- model sees only phase tools
- loops terminate
- shell is last resort

## Phase 8 — Controlled execution

An experimental implementation now generates a bounded patch over explicitly selected
tracked files, stores a diff and exact recovery evidence, and offers separate apply,
rollback and finalization commands. Application is disabled by default. Configured test
argv have time/output limits and failure triggers guarded rollback. Sessions with pending
recovery cannot expire. No commits are automatic. The empirical gate remains unmet;
see [controlled execution](18-controlled-execution.md) for exact scope and limitations.

Deliverables:

- patch generation
- patch validation
- optional human approval
- test command policy
- diff review
- rollback

Commands:

```bash
smc execute "task"
smc review <session-id>
smc patches apply <session-id>
smc patches rollback <session-id>
smc patches finalize <session-id>
```

Exit criteria:

- edits are patch-based
- writes stay inside allowed scope
- tests and diff are captured
- no automatic commits

## Phase 9 — Optional Redis

Introduce only after concurrency or remote workers justify it.

Do not block earlier phases on Redis.

## First ten implementation issues

1. Create Python package and CLI.
2. Define Pydantic domain models.
3. Implement `.smcignore`.
4. Implement repository scanner.
5. Implement artifact role classifier.
6. Implement Angular file relationship detector.
7. Implement Spring annotation detector.
8. Export repository manifest.
9. Implement knowledge front matter loader.
10. Implement retrieval trace schema. (Initial deterministic lexical trace,
    retrieval-explanation output, retrieval-failure output, and in-memory
    lexical-flow coordination contracts are complete; persistence and broader
    retrieval signals remain deferred.)
