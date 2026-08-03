# 01 — System Architecture

## 1. System context

```mermaid
flowchart TD
    U[Developer] --> CLI[SMC CLI]
    CLI --> TC[Task Controller]
    TC --> RI[Repository Intelligence]
    TC --> KE[Knowledge Engine]
    TC --> RE[Retrieval Engine]
    RE --> CB[Context Builder]
    CB --> WM[Task Session]
    CB --> LLM[LLM Provider]
    TC --> TG[Tool Governor]
    TG --> RT[Read-only Tools]
    LLM --> TC
    TC --> OBS[Observability]
```

## 2. Architectural layers

### 2.1 Interface layer

Responsibilities:

- CLI commands
- configuration loading
- human-readable output
- machine-readable JSON output

The interface layer contains no retrieval logic.

### 2.2 Application layer

Main component: `TaskController`.

Responsibilities:

- create task session
- classify task
- request repository candidates
- request knowledge candidates
- invoke retrieval
- build context packet
- invoke model
- record trace
- clean task state

### 2.3 Domain layer

Contains domain entities and policies:

- Task
- RepositoryArtifact
- KnowledgeItem
- Pattern
- ContextPacket
- RetrievalDecision
- ToolPolicy
- TaskSession

The domain layer must not depend on CLI, Redis, vLLM, or a specific database.

### 2.4 Infrastructure layer

Contains adapters:

- filesystem scanner
- Git adapter
- parser adapters
- embedding provider
- reranker provider
- SQLite or PostgreSQL persistence
- optional Redis session adapter
- vLLM provider
- shell execution adapter

## 3. Recommended repository layout

```text
smc/
├── pyproject.toml
├── README.md
├── docs/
├── src/
│   └── smc/
│       ├── cli/
│       │   ├── main.py
│       │   └── commands/
│       ├── application/
│       │   ├── task_controller.py
│       │   ├── analyze_repository.py
│       │   ├── build_context.py
│       │   └── run_benchmark.py
│       ├── domain/
│       │   ├── task.py
│       │   ├── artifact.py
│       │   ├── knowledge.py
│       │   ├── pattern.py
│       │   ├── context.py
│       │   ├── session.py
│       │   └── policies.py
│       ├── repository_intelligence/
│       │   ├── scanner.py
│       │   ├── classifier.py
│       │   ├── graph.py
│       │   └── parsers/
│       ├── knowledge/
│       │   ├── loader.py
│       │   ├── validator.py
│       │   └── store.py
│       ├── retrieval/
│       │   ├── candidate_generator.py
│       │   ├── filters.py
│       │   ├── scorer.py
│       │   └── reranker.py
│       ├── context/
│       │   ├── builder.py
│       │   ├── budget.py
│       │   ├── serializer.py
│       │   └── explainer.py
│       ├── tools/
│       │   ├── registry.py
│       │   ├── governor.py
│       │   ├── loop_detector.py
│       │   └── builtins/
│       ├── memory/
│       │   ├── store.py
│       │   ├── in_memory.py
│       │   └── redis_store.py
│       ├── llm/
│       │   ├── provider.py
│       │   ├── vllm_provider.py
│       │   └── prompts.py
│       ├── persistence/
│       │   ├── sqlite.py
│       │   └── migrations/
│       └── observability/
│           ├── trace.py
│           ├── metrics.py
│           └── logging.py
└── tests/
    ├── unit/
    ├── integration/
    └── fixtures/
```

## 4. Main runtime flow

```mermaid
sequenceDiagram
    participant D as Developer
    participant C as CLI
    participant T as TaskController
    participant R as Retrieval
    participant B as ContextBuilder
    participant M as LLM
    participant O as Observability

    D->>C: smc context "task"
    C->>T: create task
    T->>R: retrieve candidates
    R-->>T: ranked evidence + exclusions
    T->>B: build packet under budget
    B-->>T: context packet
    T->>M: optional analysis request
    M-->>T: plan or answer
    T->>O: persist trace and metrics
    T-->>C: packet + explanation
    C-->>D: output
```

## 5. Dependency rules

- `domain` imports nothing from infrastructure.
- `application` depends on domain interfaces.
- infrastructure implements domain/application ports.
- CLI calls application services.
- parsers do not call the LLM.
- retrieval does not directly format prompts.
- context builder does not execute tools.
- tool governor does not retrieve knowledge.
- working memory does not become persistent knowledge automatically.

The Context Builder now has a separate task-section seam after canonical
structured context serialization. Its planner accepts explicit task text and
preserves the exact `TaskClassification` already retained by the serialized
context; its serializer preserves that complete plan unchanged. This keeps the
existing `SerializedContext`, explanation, and stored-packet payload stable
while later context assembly remains unresolved. The seam performs no
rendering, token policy, persistence, model invocation, or CLI registration.

The next Context Builder seam comprises the
`classified_task_mandatory_rules` version 1 planner and adjacent
`canonical_mandatory_rules_section` version 1 structured serializer. The
planner accepts that serialized task section plus the complete validated
knowledge inventory and owns deterministic active-mandatory filtering,
conservative conjunctive task-scope matching, and existing
knowledge-precedence ordering while preserving both inputs unchanged.
Unresolved task dimensions widen matching so a potentially applicable
mandatory item is not silently dropped. The serializer maps only that ordered
selection one-to-one into immutable section items and preserves the complete
plan and source chain. Date evaluation, semantic conflict resolution, token
policy, assembly, persistence, human or machine rendering, model invocation,
and CLI behavior remain outside this seam.

The next Context Builder seam comprises the
`classified_task_architecture_constraints` version 1 planner. It consumes the
complete serialized mandatory-rules section and selects only active
`architecture_decision` knowledge items under the same explicit conservative
task-scope policy and existing knowledge-precedence order. An architecture
decision already emitted as a mandatory rule is not selected again; every such
identifier is exposed in `excluded_as_mandatory_rule_ids`. The complete
mandatory-rules section and knowledge inventory remain unchanged. There is no
fallback to another knowledge kind, status, scope rule, or source. The adjacent
serializer preserves every selected decision and the complete source chain.
Date evaluation, conflict resolution, token policy, assembly, persistence,
rendering, model invocation, and CLI behavior remain outside this seam.

The following Context Builder seam comprises the
`explicit_intent_stack_approved_patterns` version 1 planner and adjacent
`canonical_approved_patterns_section` version 1 structured serializer. The
planner accepts the complete serialized architecture section and validated
pattern inventory plus explicit task intents and detected numeric project-stack
versions. Exact approved status, exact intent overlap, and conjunctive
compatibility with all declared pattern stack constraints are required. Every
pattern receives an ordered decision with explicit match or exclusion evidence;
missing or unsupported version evidence never becomes a match. The serializer
maps selected patterns one-to-one in plan order, preserving the exact source
pattern, decision, every pattern field, and one-based section order. Exact
approved status remains the only approval evidence. Pattern source loading,
validity-date evaluation, token policy, assembly, rendering, persistence, model
invocation, and CLI behavior remain outside this seam.

The next Context Builder seam is the `canonical_context_sections` version 1
aggregator. The complete serialized approved-pattern section owns the terminal
source chain, so it is the aggregator's only successful input. The aggregator
preserves that source and exposes the exact seven existing serialized section
objects in canonical `ContextSectionIdentity` order. It validates shared source
continuity and does not reconstruct or reserialize sections. Rendering, packet
construction, token policy, source loading, validity-date behavior, approval
rationale, persistence, model invocation, and CLI behavior remain outside this
seam.

ADR-0005 establishes the next-consumer continuity without adding another
module: any future renderer consumes the complete successful
`AggregatedContextSections` directly and preserves it as source evidence. The
older `SerializedContext`, `ContextExplanation`, and `StoredContextPacket`
version 1 lineage remains separate and unchanged; none is a post-aggregation
consumer or evidence of a rendered seven-section packet. Exact rendering,
full-packet accounting, and any future rendered-packet storage interface remain
unresolved.

ADR-0006 establishes sequencing without adding an interface: exact rendering
precedes full-packet accounting. Future accounting must consume one complete
rendered representation and retain its exact aggregate source; section
allocations and repository-input estimates do not establish complete-packet or
cross-format budget fit. Renderer and accounting identities, representation
rules, token-estimator semantics, over-budget behavior, and all downstream
integration remain unresolved.

ADR-0007 selects human-readable Markdown as the first renderer interface to
specify, without defining or implementing that interface. The documented packet
outline remains conceptual; renderer identity, version, output type, encoding,
and every exact representation rule remain unresolved. JSON remains a separate
future renderer and cannot inherit Markdown accounting evidence. Existing
aggregate continuity, stored-packet separation, and downstream constraints are
unchanged.

## 6. MVP storage decision

Use SQLite for:

- artifact metadata
- knowledge metadata
- retrieval traces
- context packets
- benchmark results

Use filesystem for:

- original Markdown knowledge
- approved pattern source files
- exported JSON manifests

The initial `canonical_stored_context_packet` version 1 contract defines the
closed immutable payload intended for eventual context-packet storage. Packet
ownership, one-per-session cardinality, identity, and lookup evidence are now
settled: the owning `TaskSession.id` identifies the packet and is supplied to
look it up. A separate read-only application port returns a stored packet or
`None`; its lookup module preserves an existing packet by identity and converts
`None` into an explicit typed `not_found` result containing the supplied session
id. Duplicate-payload behavior, timestamps, lifecycle, retention, cleanup, and
a SQLite schema are not yet specified. A
write-only application port now accepts `replace(session_id, packet)` and its
coordinator forwards only successfully built packets, returns the same packet,
and passes upstream build failures through without writing. A narrow use case
composes the existing deterministic packet builder with that coordinator. No
production adapter, schema, migration, or persistence metadata is introduced.
ADR-0004 records these interfaces and the remaining constraints.

Do not require Redis in MVP.

Introduce Redis only when one of these becomes real:

- concurrent sessions
- remote workers
- session sharing
- process-independent TTL state
- high-volume temporary tool results

## 7. Architecture constraints

- All retrieval decisions must be explainable.
- Every artifact must have a quality classification.
- Every context packet must have a token budget.
- Excluded high-similarity artifacts must be recorded.
- Tool calls must be phase-gated.
- The system must support deterministic runs with the LLM disabled.
