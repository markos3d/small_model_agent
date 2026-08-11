# 06 — Context Builder

## 1. Responsibility

The Context Builder transforms retrieval results into a bounded, ordered context packet.

It does not discover candidates and does not call tools.

The completed Phase 3 repository context-input pipeline forms a narrower
pre-construction boundary. Planning projects successful ranked selections to
ordered metadata, loading resolves complete UTF-8 contents, estimation adds
versioned whole-input token estimates, accounting reports exact total fit, and
whole-input selection admits the longest unchanged lexical-order prefix that
fits one explicit input maximum. It preserves every omitted suffix input as
explicit budget evidence. A narrow application coordinator composes those
existing services from an existing retrieval result and explicit candidate and
context maxima, using only the existing content-reader and token-estimator
ports. It preserves the complete successful source chain and returns existing
retrieval, loading, and estimation failures unchanged. These slices and their
coordinator do not allocate the multi-section budgets, select representations
or excerpts, or perform the rendering described in this document.

The adjacent end-to-end application use case adds only the lexical retrieval
coordinator in front of that pipeline. Its explicit task text, indexed
artifacts, known modules, maxima, and ports flow through the existing services,
and it returns the final pipeline result directly. It adds no context-builder
policy and remains separate from `smc context`.

## 2. Context packet structure

```markdown
# Task
...

# Task Classification
...

# Mandatory Rules
...

# Architecture Constraints
...

# Approved Patterns
...

# Relevant Repository Evidence
...

# Excluded or Dangerous Examples
...

# Output Contract
...
```

## 3. Budget strategy

Default MVP budget:

```yaml
maximum_tokens: 10000
model_output_reserve_tokens: 3000
sections:
  task: 3%
  mandatory_rules: 15%
  architecture: 10%
  patterns: 25%
  repository_evidence: 37%
  warnings: 5%
  output_contract: 5%
```

These are starting values, not permanent constants.

`maximum_tokens` is the complete model window. The model-output reserve is not
available to context construction. Their difference is the strict positive
`maximum_context_tokens` value:

```text
maximum_context_tokens = maximum_tokens - model_output_reserve_tokens
```

For the default values, all context sections together receive exactly 7,000
tokens and 3,000 tokens remain reserved for model output. The completed
repository context-input accounting and whole-input selection contracts already
accept an explicit strict maximum. The repository-evidence handoff supplies the
canonical section capacity as that maximum; it does not supply the larger
derived total context maximum or alter repository-input selection policy.

The initial immutable allocation policy is
`percentage_largest_remainder` version 1. Its canonical section identities, in
order, are `task`, `mandatory_rules`, `architecture`, `patterns`,
`repository_evidence`, `warnings`, and `output_contract`. Task classification
is part of the `task` allocation, and excluded or dangerous examples are part
of `warnings`; they are packet headings, not additional budget identities.

Each section first receives the integer floor of its percentage of
`maximum_context_tokens`. Remaining tokens are assigned by descending
fractional remainder, with canonical section order as the stable tie-breaker.
The result records each weight, floor, remainder token, and exact allocation.
The section sum must equal `maximum_context_tokens`, and that sum plus the model
output reserve must equal `maximum_tokens`. Non-integer values, a reserve that
consumes the complete window, unknown fields, noncanonical section evidence,
and inconsistent derived totals are rejected.

This foundation allocates capacity only. It does not load knowledge or
patterns, select content for any section, select repository excerpts or
representations, split or truncate content, render or persist a packet, or
register a CLI command.

The deterministic repository-evidence handoff now connects that allocation to
the completed repository token-accounting and whole-input selection stages.
It preserves the full allocation and full repository result while extracting
only the canonical `repository_evidence` allocation as
`repository_evidence_capacity_tokens`. Consequently the default 10,000-token
model window produces a 7,000-token total context maximum and a separate
2,590-token repository-evidence capacity.

The handoff exposes all three values under those distinct meanings. The
existing nested Phase 3 selector retains its historical
`maximum_context_tokens` field name, but in a handoff result that nested field
must equal the repository-evidence capacity, not the total context maximum.
No ranking or whole-input prefix rule changes, and the handoff introduces no
excerpting, representation planning, content changes, rendering, persistence,
or CLI behavior.

The initial representation-planning contract builds only on a successful
handoff. `admitted_full_file` version 1 maps every already-admitted input,
unchanged and in lexical order, to one immutable `full_file` representation.
The plan preserves the complete handoff, all source metadata and content, exact
input estimates, exclusions, and selection decisions. Existing failure objects
pass through unchanged.

Representation accounting remains separate from broader capacities:

- `maximum_tokens` remains the complete model window
- `maximum_context_tokens` remains the capacity shared by all context sections
- `repository_evidence_capacity_tokens` remains this section's capacity
- `planned_representation_tokens` is only the exact admitted representation sum
- `remaining_repository_evidence_tokens` is section capacity minus that sum

This stage plans metadata only. It does not reconsider exclusions, excerpt,
split, truncate, render, reload, or rewrite content; rerank or diversify;
persist output; mutate source; load knowledge or patterns; register a command;
or use semantic similarity, graph proximity, recency, Git history, quality
boosts, embeddings, a reranker, or an LLM.

The first deterministic file-excerpting contract is
`admitted_full_file_lines` version 1. It consumes only a successful complete
representation plan and maps every `full_file` representation to one
`full_file_line_range` excerpt. Content and all source decisions remain
unchanged. One-based inclusive line evidence covers every LF-delimited physical
line; empty content has zero lines and absent boundaries. Existing upstream
failures pass through unchanged.

Excerpt accounting keeps all capacities and totals explicit:

- `maximum_tokens` is still the complete model window
- `maximum_context_tokens` is still the capacity shared by all sections
- `repository_evidence_capacity_tokens` is still this section's capacity
- `planned_representation_tokens` is preserved from representation planning
- `excerpt_tokens` is the exact sum of excerpt estimates
- `remaining_repository_evidence_tokens` is section capacity minus excerpt tokens

Because this initial excerpt contract preserves complete full-file content,
the excerpt total equals the planned representation total and the remaining
capacity equals the source plan's remaining capacity. Closed immutable
validation rejects missing excerpts, altered order, content, line evidence,
estimator identity, estimates, totals, or capacities. It adds no partial-range
selection, new ranking, rendering, persistence, mutation, knowledge or pattern
loading, CLI behavior, semantic retrieval, graph policy, recency, history,
quality boosts, embeddings, reranking, or model invocation.

The first deterministic repository-evidence serialization contract is
`canonical_repository_evidence_section` version 1. It maps each excerpt,
one-to-one and in canonical order, into an immutable `repository_evidence`
section item. Each item exposes the exact project-relative path, inclusion
reason, one-based inclusive line range, unchanged content, lexical and pipeline
orders, estimator identity, and estimate required to audit the section.

The serialized section retains the complete excerpt plan and repeats the
distinct model-window, total-context, section-capacity, representation,
excerpt, serialized, and remaining totals at its boundary. Serialized tokens
must equal both the exact item estimate sum and the excerpt total. Closed
validation rejects incomplete, reordered, rewritten, unknown, or inconsistent
evidence. Failures still pass through unchanged. This slice does not render a
full packet, build other sections, persist output, mutate source, change
retrieval or prefix policy, or add CLI behavior or nondeterministic policy.

The first deterministic warnings-section planning contract is
`hard_filter_repository_warnings` version 1. It reads no new source: it projects
only the hard-filter exclusions already carried by the complete serialized
repository-evidence section. Every planned warning preserves the exact source
exclusion, candidate identity, project-relative provenance and path, closed
filter reasons, and existing evidence order.

Budget-only suffix exclusions remain repository-evidence budgeting outcomes and
are never reinterpreted as unsafe-example warnings. The complete serialized
section, all nested decisions and accounting, and upstream failure objects
remain unchanged. Closed immutable validation rejects missing, reordered,
rewritten, invented, or inconsistent warnings. Planning adds no warning-budget
selection, rendering, packet construction, persistence, mutation, content
loading, classification, retrieval changes, model invocation, or CLI behavior.

The first deterministic structured warnings serializer is
`canonical_repository_warnings_section` version 1. It maps every planned
warning one-to-one and in existing warning order into an immutable section
item, retaining the exact source warning, identity, project-relative path and
provenance, closed exclusion reasons, evidence order, warning order, and
canonical section order.

The complete warnings plan and serialized repository-evidence source remain
unchanged, including every nested decision, excerpt, content value, line range,
estimator, estimate, capacity, total, hard-filter exclusion, budget-only suffix
exclusion, and failure object. Closed validation rejects missing, reordered,
rewritten, invented, unknown, or inconsistent evidence. Serialization adds no
warning prose, token estimation, budget selection, retrieval change, content
loading, unrelated section, packet rendering, persistence, mutation, model
behavior, or CLI registration.

The first deterministic context-only output-contract planner is
`context_only_output_contract` version 1. It preserves that complete serialized
warnings section as its source and projects only the documented output
requirements below into closed, immutable directives. The four required
response elements retain their documented order and remain structurally
distinct from the two ordered prohibitions.

Every nested warnings, repository-evidence, excerpt, representation, budget,
retrieval, context-input, ordering, exclusion, content, line, estimator,
estimate, total, remaining-capacity, and failure value remains unchanged.
Closed validation rejects missing, reordered, rewritten, invented, duplicated,
unknown, or inconsistent directives. Planning adds no prose rendering, token
estimation or allocation, selection, retrieval policy, content loading,
unrelated section or packet construction, persistence, mutation, model
behavior, or CLI registration.

The first deterministic output-contract serializer is
`canonical_output_contract_section` version 1. It serializes every required
response element and prohibition one-to-one into separate immutable item types
in existing canonical order, retaining each exact source directive, identity,
directive order, and section order.

The complete output-contract plan, warnings serialization and plan, repository
evidence, every upstream decision and order, exclusions, content and line
evidence, estimator, estimate, total, remaining capacity, and failure object
remain unchanged. Closed validation rejects missing, reordered, rewritten,
invented, duplicated, unknown, or inconsistent serialized directives.
Serialization adds no Markdown rendering, token estimation or allocation,
selection, retrieval change, content loading, unrelated section or packet
construction, persistence, mutation, model behavior, or CLI registration.

The first deterministic context serializer is `canonical_context` version 1.
It creates only a closed immutable boundary around the completed
`SerializedOutputContractSection`, preserving that exact object and its entire
nested source chain unchanged. Existing retrieval, loading, and estimation
failures still pass through by identity.

Because the accepted architecture does not yet define a canonical human
renderer, this contract emits no Markdown and does not claim to construct a
complete multi-section packet. It adds no missing task, rules, architecture,
or pattern content; token estimation, allocation, or selection; source
loading; persistence; mutation; model behavior; or CLI registration.

The first deterministic task-section planner is `context_task_section` version
1. It accepts explicit validated task text alongside one successful
`SerializedContext`, extracts the exact existing `TaskClassification` from the
nested retrieval trace, and retains the text, classification, source context,
canonical `task` section identity, and planner identity unchanged in one
immutable plan. Existing retrieval, loading, and estimation failures pass
through by identity.

The adjacent `canonical_context_task_section` version 1 serializer preserves
that complete plan, task text, classification, and source context in one closed
immutable structured section. Neither contract interprets or reclassifies the
task, estimates or selects tokens, renders Markdown or JSON, adds missing
rules, architecture, or patterns, changes the existing context or stored
packet, persists state, invokes a model, or registers CLI behavior.

The first deterministic mandatory-rules planner is
`classified_task_mandatory_rules` version 1. It consumes the completed
serialized task section and a complete already-validated knowledge inventory.
Only active mandatory items are eligible. Populated scope dimensions are
conjunctive: resolved stack and module values match exactly, and a resolved
artifact target matches either its exact value or a stack-qualified suffix such
as `angular_component`. Mixed or unknown stack, absent module, and unknown
artifact target are unresolved and therefore do not silently exclude a
potentially applicable mandatory item. The selected items use the existing
knowledge-precedence order.

The immutable plan preserves the complete task section and inventory, including
every deprecated, non-mandatory, and out-of-scope item. Existing upstream
failures pass through by identity. With no explicit as-of value, version 1 does
not interpret validity dates. It also performs no semantic conflict resolution,
token estimation, budget preservation, assembly, loading, persistence,
rendering, model invocation, or CLI registration.

The adjacent deterministic structured serializer is
`canonical_mandatory_rules_section` version 1. It maps every selected
`KnowledgeItem` one-to-one and in existing plan order into an immutable item,
retaining the exact source rule, metadata, scope, validity dates, content,
provenance, and one-based section order. The complete mandatory-rules plan,
knowledge inventory, serialized task section, context, and nested source chain
remain unchanged; existing failures pass through by identity. Closed validation
rejects missing, reordered, rewritten, invented, unknown, or inconsistent
evidence. Serialization adds no date evaluation, conflict resolution, token
estimation or budgeting, packet assembly, source loading, persistence, Markdown
or JSON rendering, model behavior, or CLI registration.

The first deterministic architecture-constraints planner is
`classified_task_architecture_constraints` version 1. It consumes the complete
serialized mandatory-rules section and its preserved validated knowledge
inventory. Only active `architecture_decision` items are eligible. It reuses
the mandatory-rules planner's explicit conservative conjunctive task-scope
matching and the existing knowledge-precedence order.

An eligible architecture decision already emitted as a mandatory rule is not
selected again. The plan exposes every such identifier, in existing
mandatory-rule order, as `excluded_as_mandatory_rule_ids`. This is an explicit
deduplication rule, not a fallback: no constraint, rule, guideline, inactive
item, unrelated source, or inferred content can replace a missing architecture
decision. The complete serialized mandatory-rules section, inventory, task
section, context, and nested source chain remain unchanged; existing failures
pass through by identity.

The adjacent `canonical_architecture_constraints_section` version 1 serializer
maps every selected decision one-to-one and in plan order into an immutable
structured item. It retains the exact source decision, metadata, scope,
validity dates, content, provenance, and one-based section order. The complete
plan, mandatory-rule exclusion IDs, serialized mandatory-rules section,
inventory, task section, context, and nested source chain remain unchanged;
existing failures pass through by identity. Closed validation rejects missing,
reordered, rewritten, invented, unknown, or inconsistent evidence.

These contracts perform no validity-date evaluation, semantic conflict
resolution, token estimation or budgeting, approved-pattern selection, packet
assembly, source loading, persistence, Markdown or JSON rendering, model
invocation, or CLI registration.

The first deterministic approved-pattern planner is
`explicit_intent_stack_approved_patterns` version 1. It consumes the complete
serialized architecture-constraints section, the complete validated pattern
inventory, explicit symbolic task intents, and explicit detected numeric
project-stack versions. A pattern is selected only when its status is
`approved`, at least one pattern intent exactly equals a supplied task intent,
and every declared pattern stack constraint is compatible with the supplied
version for that stack. These requirements are conjunctive and there is no
fallback from missing task intents or stack versions.

Version 1 supports numeric dotted versions and the operators `>=`, `>`, `<=`,
`<`, and `==`; comma-separated clauses are conjunctive. A missing project
stack, incompatible version, or unsupported constraint is explicit exclusion
evidence rather than an inferred match. Every inventory pattern receives one
decision in `(id, metadata_path)` order. Each decision retains the exact source
`Pattern`, exact matched intents, one compatibility check per declared stack,
and every applicable closed exclusion reason. Selected patterns use the same
canonical order. The complete inventory and serialized architecture source
chain remain unchanged; existing upstream failures pass through by identity.

The adjacent `canonical_approved_patterns_section` version 1 serializer maps
selected patterns one-to-one and in plan order. Every immutable structured item
retains the exact source `Pattern` and selection decision, exposes every
existing pattern field unchanged plus one-based section order, and uses exact
`approved` status as the only available approval evidence. It invents no
approval rationale and loads no source-file content. The complete plan,
inventory, serialized architecture section, and nested source chain remain
unchanged; existing failures pass through by identity. Closed validation
rejects missing, reordered, rewritten, invented, unknown, or inconsistent
evidence.

These contracts perform no validity-date evaluation, source loading, token
estimation or budgeting, packet assembly, rendering, persistence, model
invocation, or CLI registration.

The first deterministic context-section aggregator is
`canonical_context_sections` version 1. It accepts only the complete successful
`SerializedApprovedPatternsSection`, which is the terminal source containing
all seven serialized sections through its nested chain. The closed immutable
aggregation preserves that exact source and exposes the exact existing `task`,
`mandatory_rules`, `architecture`, `patterns`, `repository_evidence`,
`warnings`, and `output_contract` section objects in canonical
`ContextSectionIdentity` order.

Closed validation rejects unsupported aggregation identity, noncanonical
section order, or entries that do not preserve the one shared source chain.
Existing upstream failures pass through by identity. The aggregator does not
reconstruct or reserialize a section and introduces no token estimation,
allocation, or selection; validity-date behavior; source loading; approval
rationale; rendering; packet construction; persistence; mutation; model
invocation; or CLI registration.

ADR-0005 accepts the aggregate itself as the direct structured source for any
future renderer. A behavior-free assembly wrapper would duplicate the ordering
and continuity interface already owned by `AggregatedContextSections`, so none
is introduced. The earlier `SerializedContext`, `ContextExplanation`, and
`StoredContextPacket` version 1 lineage remains separate and unchanged; it is
not a post-aggregation consumer and does not become a rendered seven-section
packet. Exact human and machine representation, full-packet token accounting,
and any future rendered-packet persistence interface remain unresolved.

ADR-0006 fixes only the order of those unresolved contracts. Exact rendering
must precede full-packet accounting. Future accounting consumes one complete
rendered representation and retains its exact aggregate source; it cannot sum
section allocations or repository-input estimates and call the result a full
packet cost. Accounting for one format is not evidence for another. Exact
renderer and accounting interfaces, over-budget behavior, persistence,
explanation, model, and CLI integration remain unresolved.

ADR-0007 selects human-readable Markdown as the first exact renderer interface
to specify. The packet structure in section 2 remains a conceptual outline, not
an accepted rendering interface: exact identity, version, output type, encoding,
headings, item projection, escaping, whitespace, separators, and empty-section
behavior remain unresolved. No renderer is introduced. JSON remains a separate
future renderer and cannot reuse future Markdown accounting as evidence of its
own cost or fit.

ADR-0008 now accepts that exact interface. `canonical_context_markdown` version
1 maps one complete successful `AggregatedContextSections` directly to an
immutable Unicode `text/markdown` result that retains the exact aggregate. It
passes retrieval, loading, and estimation failures through by identity. The
accepted projection fixes the eight exact packet headings emitted from the
seven canonical sections, item labels and ordering, dynamic backtick literal
blocks for arbitrary source text, LF-only renderer whitespace, separators, one
final LF, and `_None._` for empty item sections. It emits no bytes and renders
no allocation, estimate, or remaining-capacity values. That exact renderer is
now implemented.

ADR-0009 now accepts `canonical_context_markdown_accounting` version 1 as the
Markdown full-packet accounting interface. One successful
`RenderedContextMarkdown` is supplied unchanged to one injected Markdown token
estimator; the result retains that exact rendering, renderer source, estimator
identity, and estimate. The accountant derives `maximum_context_tokens` from
the aggregate's preserved allocation chain rather than accepting disconnected
request evidence, then reports exact within-budget remaining tokens or
exceeds-budget excess tokens. Invalid estimator evidence produces one closed
Markdown-specific estimation failure. Existing upstream failures bypass the
estimator and pass through by identity. The seam consumes Unicode text and
selects no encoding, packet bytes, estimator adapter, JSON behavior,
over-budget mutation policy, persistence, explanation, model invocation, or
CLI integration. The deterministic interface is now implemented and tested
with an injected test estimator; no production estimator adapter is selected.

ADR-0010 selects the production Markdown estimator as the next Phase 4
interface to specify. This is a work-order decision only: estimator algorithm,
tokenizer, model relationship, dependency, configuration, identity, exception
semantics, adapter, and implementation remain unresolved. The future adapter
must satisfy the existing one-call Unicode Markdown estimator seam and preserve
the exact rendered object and its own complete identity. Over-budget behavior
remains evidence without mutation policy, and JSON remains an independent
future renderer with separate accounting.

ADR-0011 accepts `qwen35_27b_context_markdown_tokenizer` version 1 as that
production adapter contract. The adapter eagerly reads one explicitly
configured absolute local path, verifies the fixed `Qwen/Qwen3.5-27B`
`tokenizer.json` digest, and retains one tokenizer created with exactly
`tokenizers==0.23.1`. It encodes the complete exact Unicode Markdown once with
no added special tokens, truncation, padding, adapter-owned preprocessing,
fallback, or network access, then preserves the same rendered object in its
port response.
Its adapter-owned initialization and execution exceptions remain outside the
accounting result union. ADR-0009's upstream bypass, validation order, maximum
traversal, budget outcomes, and no-mutation semantics are unchanged. No
encoding or packet bytes are introduced; JSON accounting and the existing
stored-packet lineage remain independent. The adapter is now implemented and
tested directly at the existing application seam, but it is not wired.

ADR-0012 selects the response to successful Markdown `exceeds_budget` evidence
as the next Phase 4 interface to specify. It accepts no response policy or
implementation: ADR-0009's upstream bypass, exact source continuity, one
estimator call, validation order, and immutable successful over-budget evidence
remain unchanged. No mutation, retry, runtime wiring, configuration, CLI, JSON,
persistence, model, or stored-packet lineage behavior is introduced.

ADR-0013 accepts the fail-closed response contract. One completed Markdown
accounting-result union is dispatched exactly once: existing upstream and
Markdown estimation failures and a successful `within_budget` accounting object
pass through by identity, while a successful `exceeds_budget` accounting object
produces one terminal `ContextMarkdownBudgetExceededFailure` retaining that
exact accounting object. The later failure does not change the nested
accounting success or duplicate its evidence. The response owns no collaborator,
recovery, mutation, re-rendering, re-estimation, retry, persistence, model, JSON,
runtime, CLI, configuration, or stored-packet authority. The exact contract is
now implemented and tested directly at the application seam without runtime
integration.

ADR-0015 accepts the exact independent `canonical_context_json` version 1
renderer, which is now implemented and tested directly at the application seam.
One successful aggregate is projected into the complete compact deterministic
Unicode JSON representation and retained as the result's exact source object;
existing upstream failures pass through unchanged by identity. The renderer is
independent of Markdown representation, accounting, and budget response and
introduces no accounting, persistence, runtime, CLI, configuration, or
stored-packet behavior.

ADR-0016 selects independent JSON full-packet accounting as the next Phase 4
interface to specify without defining or implementing that interface. The
future contract must consume the complete exact `RenderedContextJson`, retain
that rendering and its aggregate by object identity, and obtain JSON-specific
evidence for every accepted syntax, escape, separator, and final LF. ADR-0009's
Markdown accountant and ADR-0013's terminal fail-closed response remain closed
and unchanged; neither supplies JSON evidence or fallback authority. JSON
accounting semantics, estimator behavior, over-budget response, bounded
recovery, tokenizer-artifact provisioning, runtime wiring, persistence,
configuration, CLI behavior, model invocation, and the pre-aggregation
stored-packet lineage remain unresolved.

ADR-0017 accepts the exact independent JSON full-packet accounting interface.
`canonical_context_json_accounting` version 1 consumes one completed JSON
rendering result and, on success, calls one JSON-specific estimator exactly once
for the entire accepted Unicode text. Its accounting or estimation-failure
evidence preserves the exact `RenderedContextJson` and nested aggregate by
identity. The accountant derives the authoritative total context maximum from
that aggregate's accepted repository-evidence allocation chain; it accepts no
duplicate maximum. Existing retrieval, loading, and repository-input estimation
failures bypass every JSON estimator interaction and pass through unchanged by
identity. All JSON estimator, failure, accounting, and budget-outcome types are
separate from Markdown. ADR-0009 and ADR-0013 remain unchanged, and the stored
packet lineage remains disconnected. The interface is now implemented and
tested directly with a test JSON estimator; production estimation, over-budget
response, runtime and deployment behavior, persistence, mutation, recovery,
and lineage changes remain unresolved.

ADR-0018 selects a production JSON token-estimator adapter as the next Phase 4
interface to specify. The decision adds no adapter contract or code and selects
no algorithm, tokenizer, target model, artifact, dependency, identity,
configuration, initialization, caching, or exception behavior. A future
contract must satisfy the existing JSON-specific estimator port for the
complete exact `RenderedContextJson` and preserve that rendering by identity.
The Markdown adapter and all Markdown identities, implementations, estimates,
accounting, and responses remain separate and cannot supply JSON evidence.
JSON over-budget response, provisioning, runtime wiring, persistence, encoding,
packet bytes, CLI/configuration behavior, recovery, mutation, model invocation,
and stored-packet lineage changes remain unresolved.

The first deterministic context explainer is
`canonical_context_explanation` version 1. It creates only a closed immutable
evidence boundary around the exact completed `SerializedContext`. That source
context already carries the documented included repository items,
source/provenance, lexical scores and reasons, token estimates, hard-filter
policy effects, and hard-filter and budget exclusions through its nested
canonical chain. The explainer preserves the complete context and every nested
object unchanged; existing retrieval, loading, and estimation failures pass
through by identity.

Because no canonical explanation prose or separate projection is specified,
this contract invents neither. It does not change retrieval, classification,
ranking, prefix selection, budgeting, token estimation, directive planning, or
serialization; load any source; render or persist a packet; mutate state;
invoke a model; or register `smc explain-context`.

The initial stored-context packet payload contract is
`canonical_stored_context_packet` version 1. It wraps the exact completed
`ContextExplanation` in one closed immutable `StoredContextPacket`, preserving
the explanation and its complete nested canonical chain unchanged. Existing
retrieval, loading, and estimation failures still pass through by identity.

This is the narrowest boundary supported by the accepted architecture. SQLite
is the intended storage technology. A persisted packet is owned by one
`TaskSession`, at most one exists per session, and the owning `TaskSession.id`
is both its identity and lookup evidence. The canonical payload remains
unchanged. A read-only application port loads by session id and returns a packet
or `None`. Its lookup module returns the exact packet when present or maps
`None` to an explicit typed `not_found` result carrying the same session id.
Duplicate-payload behavior, timestamps, lifecycle, retention, cleanup, and a
database schema are not specified. The
write-only application port exposes `replace(session_id, packet)`. Its narrow
coordinator sends only successfully built packets, returns the exact packet
after a successful call, and passes upstream build failures through unchanged
without calling the port. A narrow use case composes the existing builder and
coordinator from the explanation result and supplied session id. No production
adapter, schema, migration, persistence-failure policy, rendering, model
invocation, or context CLI behavior is added. ADR-0004 records the accepted
interfaces and deferred semantics.

## 4. Priority order

When budget is exceeded, preserve:

1. task
2. mandatory rules
3. target files
4. approved pattern summary
5. architecture constraints
6. adjacent files
7. recommendations
8. historical context

Never truncate mandatory rules silently.

## 5. File representation

Do not always include full files.

Supported representations:

- full file
- relevant symbol
- relevant line range
- structural summary
- dependency summary
- diff since base branch

The representation must include path and reason.

## 6. Pattern representation

Patterns should be summarized first.

Include full source only when needed.

Pattern section must explicitly state:

- what may be copied
- what must not be copied
- why the pattern is approved
- source provenance

## 7. Warning section

Example:

```text
Do not use these files as templates:
- customer-table.mock.ts — mock data
- customer-table.stories.ts — Storybook
- legacy-customer-table.component.ts — deprecated
```

This is part of model guidance and traceability.

## 8. Output contract

For context-only mode:

```text
Return:
1. concise task interpretation
2. files that should change
3. implementation plan
4. risks and unknowns

Do not write code.
Do not call tools not listed by the runtime.
```

## 9. Serialization formats

Human-readable Markdown:

```bash
smc context "task"
```

Machine-readable JSON:

```bash
smc context "task" --format json
```

## 10. Explainability

Every included section must map back to retrieval decisions.

Command:

```bash
smc explain-context <context-id>
```

Output:

- included item
- source
- score
- reason
- token cost
- policy effects
- alternatives excluded

The initial structured boundary exposes this evidence through the preserved
canonical context chain. Human-readable rendering, persistence and the command
remain future work.

## 11. Acceptance criteria

- packet is below configured budget
- mandatory rules are never silently dropped
- every repository excerpt has path and inclusion reason
- explicit warnings list dangerous examples
- context is reproducible from stored trace
