# SMC — Small Model Coding Runtime

The agreed scoped implementation through Phase 8 is complete. The
[current handoff](docs/53-implementation-closeout-20261013.md) records 1,991 passing tests,
the isolated live patch/verification/rollback checks and the built wheel. Human Phase 5
acceptance and model semantic correctness remain open; see
[the consolidated status](docs/16-remaining-implementation.md).

SMC is a terminal-first runtime for improving the effectiveness of smaller local language models on company-specific software development tasks.

The first target environment is:

- Qwen 27B served through vLLM
- Angular
- Java / Spring Boot
- PostgreSQL
- local embedding model
- BAAI reranker
- Linux or WSL terminal workflow

SMC is not intended to compete with GitHub Copilot, Codex, OpenCode, or other general-purpose coding agents.

Its purpose is to improve everything around a smaller local model:

- repository understanding
- company and project knowledge
- approved pattern selection
- anti-pattern filtering
- context construction
- tool governance
- task-scoped working memory
- validation and observability

## Core hypothesis

A smaller model often fails not because it lacks programming knowledge, but because it receives:

- too much context
- irrelevant context
- low-quality examples
- mock or demo code
- conflicting instructions
- unrestricted tools
- no explicit workflow

SMC attempts to make model behavior more reliable by controlling those inputs.

## Project status

The [user testing package](docs/45-user-testing-package-20261012.md) includes the completed
canonical and production live AI evaluations, source-grounded recommendations and concrete
PowerShell commands. AI scores remain separate from human Phase 5 acceptance.

For practical use in Serbian, start with the [user manual](docs/21-korisnicki-manual.md):
setup, daily planning, saved sessions, controlled changes, benchmarking and next steps.

For current implementation scope and outstanding acceptance work, use the
[completion audit](docs/16-remaining-implementation.md). The
[reserved final-answer step](docs/28-budget-finalization.md) has now been evaluated in
[the October live run](docs/benchmarks/solar-tool-loop/quality-six-budget-live-20261006/README.md):
tools produced 5/6 final answers with mixed AI quality judgments; human acceptance remains open.
`smc doctor` reports effective runtime provider and execution configuration offline.

The [24-task A–D expansion](docs/32-phase5-expansion-20261008.md) has now completed
96 attempts: A/B/C/D saved 24/17/22/22 nonempty answers. D included 20/36 predeclared
required paths; explicit C selections included 36/36. Human evaluation remains open.

The read-only repository/context runtime and four-baseline benchmark infrastructure are
implemented. Phase 5 empirical validation is still open; model-serving infrastructure and
real-work benchmark data are not included. See the [first benchmark guide](docs/14-first-benchmark.md)
for document preparation, execution, automated measurements, and remaining evaluation work.

`smc benchmark report-metrics` reports runtime, context-size, and retrieval measurements
from stored runs for all four baselines. `smc benchmark compare-metrics` compares two runs
over the same complete suite, with exact differences and explicit missing measurements.
Both commands work without a model connection or completed human-scoring sheets.

`smc benchmark preflight` now checks every A–D task input offline through the production
preparers and compares message hashes across repeated preparation. It reports missing
tokenizers and other blockers before model calls. A three-task real-work pilot draft and
human-scoring handoff are described in [the preflight guide](docs/20-benchmark-preflight-and-pilot.md).
These checks do not establish empirical benchmark success.

The [Solar technical pilot](docs/22-solar-technical-pilot-results.md) now has 24 stored
model attempts: 20 returned answers and four timed out; all six baseline-B answers
attempt unavailable tools. Two separate longer-timeout diagnostics completed. An offline
human-review page and a 24-task expansion are prepared; human scores and empirical
acceptance remain open. Tasks and C selections are explicitly assistant-prepared.

A separate [AI evaluation pilot](docs/benchmarks/solar-ai-evaluation/README.md) now scores
the ten distinct saved answers against source-backed criteria. It includes per-answer
rationales and an executable RxJS counterexample to one proposed plan. This retrospective
assessment preserves missing answers and human scoring sheets; it does not establish
independent human acceptance or a general baseline winner.

A separate [experimental tool loop](docs/benchmarks/solar-tool-loop/README.md) now sends
real function schemas, executes admitted repository tools through `ToolGovernor`, and
returns results with their call IDs. Its frozen tool-free controls and per-step event
journals remain separate from canonical A–D runs. Preparation works offline; named
SMC verification commands require separate explicit configuration and inclusion.

`smc plan "task" --project PATH` now gathers indexed production-source excerpts and asks
the configured local model for a read-only proposal. Qwen3.8 planning uses the server's
own chat tokenizer. `--prepare-only` works offline, and `--output FILE` saves a new UTF-8
artifact. See [read-only planning](docs/15-read-only-planning.md) for the initial retrieval
scope, configuration, token budgets and limitations. This does not open coding execution
or change canonical benchmark evidence.

Planning validates structured proposals and checks citations against the exact supplied
source lines. It can gather missing source evidence for one bounded follow-up; use
`--evidence-rounds 1` for a single model call. JSON results preserve each round and reject
invalid answers as incomplete. Citation validity does not prove a model's conclusions.

Live planning also integrates indexed graph evidence, optional embedding/reranker services,
scoped knowledge and instructions, a bounded opt-in repair, and task-local tool governance.
`smc sessions list`, `smc review <session-id>` and `smc sessions clean` manage retained
planning results. Experimental `smc execute "task" --allow-path FILE` now prepares a patch
preview; separate `smc patches apply`, `rollback` and `finalize` commands manage application
and recovery. Source application is disabled by default. See
[controlled execution](docs/18-controlled-execution.md) and
[remaining implementation](docs/16-remaining-implementation.md) for the supported scope
and the still-open empirical benchmark.

Start with:

1. [`docs/00-overview.md`](docs/00-overview.md)
2. [`docs/01-system-architecture.md`](docs/01-system-architecture.md)
3. [`docs/02-domain-model.md`](docs/02-domain-model.md)
4. [`docs/11-roadmap.md`](docs/11-roadmap.md)
5. [`docs/12-codex-initial-prompt.md`](docs/12-codex-initial-prompt.md)
6. [`docs/13-phase-0-1-plan.md`](docs/13-phase-0-1-plan.md)

## Initial commands

The first prototype should support:

```bash
smc init
smc analyze
smc context "Add filtering to the customer table"
smc benchmark run
```

The ID-based `smc explain-context <context-id>` interface is deferred. The
completed transient context command does not persist rendered JSON or create a
lookup identity; adding that command requires a separately approved persisted
rendered-JSON lineage and must not connect rendered JSON to
`StoredContextPacket` version 1 implicitly.

The first implementation must remain read-only. It should not modify source code.

## Phase 0 development

Requirements:

- Python 3.12 or newer
- `uv`

Set up and run the quality gates:

```bash
uv sync --extra dev
uv run python scripts/check.py
```

Available commands:

```bash
uv run smc --help
uv run smc init
uv run smc analyze
uv run smc doctor
uv run smc knowledge list
uv run smc knowledge validate
uv run smc patterns list
uv run smc patterns propose --help
uv run smc patterns validate
uv run smc context --help
```

`smc analyze [PATH]` loads `.smc/config.yaml`, stores the completed scan in
SQLite, and then publishes the five deterministic manifests in `.smc/`.
Repository IDs are SHA-256 identities of the canonical project-root location,
so the absolute root is never exported or displayed. Each scan attempt receives
a fresh UUID-based ID, and a Git commit SHA is recorded only when `HEAD` can be
resolved.

`smc knowledge validate [PATH]` loads Markdown items from the configured company,
project, and stack knowledge directories, validates their YAML front matter, and
reports deterministic results without modifying the source documents.

`smc knowledge list [PATH]` provides a deterministic read-only inventory of all
validated knowledge, including active and deprecated items. It does not perform
task-scope selection, conflict resolution, retrieval filtering, ranking, or
semantic interpretation.

`smc patterns validate [PATH]` loads `pattern.yaml` files from the configured
pattern directory, validates their metadata and associated source paths, and
reports deterministic results without modifying pattern files.

`smc patterns list [PATH]` provides a deterministic read-only inventory of all
validated patterns, including candidate, deprecated, and forbidden entries. It
does not perform retrieval filtering, ranking, or pattern selection.

`smc patterns propose <SOURCE> --project <PATH> ...` produces a deterministic
read-only preview of candidate `pattern.yaml` metadata and the source-copy plan.
It requires explicit semantic metadata, a clean Git worktree with a resolvable
`HEAD`, and a completed `smc analyze` scan that still matches repository
contents. It never writes files, infers related files, invokes an LLM, or
approves a pattern.

Phase 3 has begun with an immutable, deterministic task-classification contract
and a rule-first application service. It classifies stack, intent, artifact
target, feature module, and risk with stable explanation codes. The completed
retrieval path is now consumed by the Phase 4 `smc context` command.

Phase 3 also includes deterministic lexical candidate generation over already
indexed repository artifacts. It preserves repository-artifact identity and
provenance, exposes exact token evidence with stable reason codes, and keeps
candidate generation separate from filtering, scoring, ranking, and selection.

The repository-artifact hard-filtering slice applies deterministic policy to
those generated candidates. Every lexical match receives an immutable
included or excluded decision, unsafe matches remain visible with their lexical
evidence, and centralized role, quality, and safety-evidence policy runs before
scoring. Only production artifacts and explicitly targeted migrations can pass
this initial policy.

The deterministic lexical-scoring slice scores only included repository
candidates from their recorded token-to-metadata evidence. Immutable score
decisions expose closed reason and component codes, fixed integer weights, exact
evidence counts, component points, and a validated total. Excluded candidates
remain visible and unscored.

The deterministic lexical-ranking slice orders scored, included candidates by
descending lexical total. Equal totals use the canonical candidate identity and
provenance key as an explicit stable tie-breaker. Rank is separate from score,
and excluded candidates remain visible after the ranked set with no rank or
tie-breaker. Ranking does not truncate, diversify, select, rerank, persist
traces, build context, or use semantic, graph, quality, intent, recency, Git
history, embedding, or LLM signals.

The deterministic retrieval-explanation output slice projects the complete
validated trace into explicit output views without flattening it. It repeats
the overall outcome and canonical five-stage explanation, exposes included
candidates in their existing rank order, and keeps excluded candidates visible
with their complete candidate, filter, score, and rank decisions. Construction
is immutable, read-only, in-memory, and is not registered as a CLI command.

The adjacent deterministic retrieval-failure output slice represents invalid
input and inconsistent candidate evidence with closed failure and reason codes,
fixed explanations, and only normalized project-relative diagnostic evidence.
Its `failed` outcome remains distinct from valid empty-index and no-match
retrieval explanations. It does not retain exception text, tracebacks, absolute
paths, secrets, or environment-dependent details and is not registered as a
CLI command.

The deterministic in-memory retrieval-flow coordinator composes task
classification, lexical candidate generation, repository hard filtering,
lexical scoring, lexical ranking, trace construction, and explanation
construction. It returns the existing explanation output for matches,
empty-index, and no-match outcomes, or the existing closed failure output for
known invalid task and candidate-reconciliation boundaries. It performs no I/O,
selection, persistence, context construction, source mutation, or CLI
registration.

The deterministic ranked-candidate selector applies an explicit strict positive
maximum to successful coordinator explanations. It preserves the exact lexical
rank prefix with complete rank decisions, keeps every hard-filter exclusion
visible and unchanged, treats empty-index and no-match outcomes as successful
empty selections, and passes existing retrieval failures through unchanged.
It remains read-only, in-memory, and separate from context construction,
persistence, diversification, reranking, file-content access, and CLI
registration.

The deterministic repository context-input planner projects successful
selections to ordered metadata-only inputs. Each input preserves the existing
candidate identity, complete indexed provenance, original lexical rank, and
inclusion reason; exclusions, empty outcomes, and failures remain unchanged.
The planner does not read contents, budget tokens, choose representations,
render context, persist output, or register a CLI command.

The adjacent deterministic repository context-input loader resolves only those
planned repository-relative paths through an explicit read port. Its filesystem
adapter returns exact UTF-8 file contents in planned order and rejects escapes,
path-evidence disagreement, missing or non-file paths, unreadable or invalid
UTF-8 files, and inputs changed while loading under closed failure codes. It
preserves all planned metadata and exclusions, keeps valid empty outcomes
successful, and passes existing retrieval failures through unchanged. It does
not budget tokens, select excerpts or representations, render or persist
context, mutate source, or register a CLI command.

The deterministic repository context-input token estimator projects successful
loaded inputs through an explicit estimation port. The initial versioned adapter
uses the stable `ceil(UTF-8 byte length / 4)` contract, while the application
validates returned estimator identity, candidate identity, path, one-based
order, exact content, and strict non-negative integer estimates. It preserves
the complete loaded result and every exclusion, returns valid empty outcomes,
passes existing retrieval and loading failures through unchanged, and stops on
the first closed evidence failure. It does not allocate budgets, truncate or
select content, render or persist context, mutate source, or register a CLI
command.

The adjacent deterministic repository context-input token accountant consumes
that complete estimated result plus an explicit strict positive maximum. It
preserves every input, estimate, estimator identity, source outcome, and
hard-filter exclusion unchanged; computes only their exact sum; and reports a
closed `within_budget` or `exceeds_budget` outcome with exact remaining or
excess tokens. Empty outcomes are successful zero-total fits, while all
upstream failures pass through as the same objects. It does not allocate
section budgets, truncate or omit inputs, choose excerpts or representations,
render or persist context, mutate source, or register a CLI command.

The deterministic whole-input budget selector consumes that complete
accounting result. It admits every input when the total fits; otherwise it
admits only the longest lexical-order prefix whose existing estimates fit the
maximum. Every non-admitted input remains complete and ordered as explicit
immutable budget-exclusion evidence. The result exposes exact admitted,
excluded, and remaining token totals while preserving the accounting,
estimator, outcome, maximum, inputs, estimates, and hard-filter exclusions.
Empty outcomes retain the complete maximum, and upstream failures pass through
by identity. It does not split, truncate, rewrite, reorder, or render inputs;
allocate section budgets; persist output; mutate source; or register a CLI
command.

The deterministic repository context-input pipeline coordinator composes only
the existing ranked-candidate selection, metadata planning, content loading,
token estimation, total accounting, and whole-input budget selection services.
It accepts the existing retrieval result, explicit strict positive candidate
and context maxima, and the existing content-reader and token-estimator ports.
Its result is the final selector result unchanged: successful results retain
the complete nested source chain and all evidence, while retrieval, loading,
and estimation failures pass through without reclassification. Empty-index and
no-match outcomes are successful empty selections with the complete context
maximum remaining. The coordinator adds no retrieval or budgeting decision,
partial success, rendering, persistence, mutation, or CLI registration.

The deterministic repository context-input application use case forms the
smallest end-to-end boundary over indexed repository artifacts. It accepts
explicit task text, known feature modules, candidate and context maxima, and
the existing content-reader and token-estimator ports; delegates lexical
retrieval and the complete context-input pipeline to their existing
coordinators; and returns the pipeline result unchanged. Successful results
retain the full classification-to-selection source chain and every exclusion.
Retrieval, loading, and estimation failures retain their existing objects,
while empty-index and no-match outcomes remain successful empty selections
with the full context maximum. The use case adds no policy, reconstruction,
rendering, persistence, source mutation, or CLI registration.

The initial Phase 4 section-budget foundation defines a separate immutable,
versioned allocation contract. `maximum_tokens` is the complete model window;
subtracting the strict integer `model_output_reserve_tokens` produces
`maximum_context_tokens`, the capacity shared by all context sections. The
allocator applies the documented weights
to seven canonical section identities using exact percentage floors, largest
fractional remainder, and canonical-order tie-breaking. It validates all
repeated identity, weight, derived-maximum, remainder, section-total, and
full-window accounting evidence.

The deterministic repository-evidence handoff preserves that complete
allocation and the complete existing repository context-input result while
routing only the canonical `repository_evidence` allocation into unchanged
token accounting and whole-input prefix selection. It explicitly distinguishes
the complete model window, the derived total context maximum, and the smaller
repository-evidence capacity (10,000, 7,000, and 2,590 tokens under the default
values). Repository ranking and selection policy remain unchanged, and no
content, excerpt, representation, rendering, persistence, mutation, model, or
CLI behavior is introduced.

The next bounded Phase 4 contract adds deterministic repository-evidence
representation planning. `admitted_full_file` version 1 preserves the complete
handoff and creates immutable `full_file` metadata only for inputs already
admitted by the whole-input prefix policy. Identities, provenance, lexical
order, source content, token estimates, exclusions, and failure objects remain
unchanged. Exact planned and remaining repository-evidence token totals stay
distinct from the full model window, total context maximum, and section
capacity.

The deterministic `admitted_full_file_lines` version 1 excerpting contract now
maps each planned representation to one immutable, one-based full-file line
range. It preserves the complete plan, content, metadata, order, estimator
identity, estimates, exclusions, and failures. Empty content has zero lines and
no boundaries; non-empty content uses exact LF-delimited physical-line
evidence. Planned representation tokens, excerpt tokens, and remaining
repository capacity are independently named and exactly validated. This slice
does not reconsider inputs, select partial ranges, rerank, render, persist,
mutate source, load other content, invoke a model, or register a CLI command.

The `canonical_repository_evidence_section` version 1 serializer now projects
that completed excerpt plan into one immutable, ordered repository-evidence
section. Every item carries its exact path, inclusion reason, inclusive line
range, unchanged content, lexical and pipeline orders, estimator identity, and
token estimate. The complete nested plan, exclusions, source decisions,
capacities, representation and excerpt totals, serialized total, remaining
capacity, and upstream failures remain unchanged. Closed validation rejects
incomplete, reordered, rewritten, or inconsistently accounted evidence. This
bounded slice does not render the full context packet, build other sections,
persist output, mutate source, change selection policy, or register a command.

The `hard_filter_repository_warnings` version 1 planner now projects only the
hard-filter exclusions already preserved by that serialized section into one
immutable, canonically ordered `warnings` plan. Every warning retains the exact
source exclusion, candidate identity, project-relative provenance and path,
closed exclusion reasons, and existing exclusion order. The complete serialized
repository-evidence section remains the unchanged source, while budget-only
suffix exclusions remain separate and never become warnings. Closed validation
rejects missing, reordered, rewritten, invented, or inconsistent warning
evidence. Existing failures still pass through unchanged. This slice adds no
classification, retrieval, budgeting, rendering, persistence, mutation, other
context sections, model behavior, or CLI registration.

The `canonical_repository_warnings_section` version 1 serializer now maps every
planned warning one-to-one, in existing warning order, into a closed immutable
structured section item. Each item preserves its exact source warning,
candidate identity, project-relative provenance and path, closed exclusion
reasons, evidence order, warning order, and canonical section order. The
complete warnings plan and nested serialized repository-evidence source remain
unchanged, including budget-only suffix exclusions and upstream failures.
Closed validation rejects missing, reordered, rewritten, invented, unknown, or
inconsistent evidence. This slice creates no warning prose or token estimates,
performs no budgeting or selection, and adds no rendering, persistence,
retrieval, file loading, packet construction, model behavior, or CLI command.

The `context_only_output_contract` version 1 planner now adds the smallest
structured output-contract section over that complete warnings serialization.
It represents the four documented required response elements separately from
the two documented prohibitions, using closed identities and exact canonical
order. The complete serialized warnings section remains the unchanged source,
including its warnings plan, serialized repository evidence, every nested
decision and order, content and line evidence, estimator and accounting value,
hard-filter exclusion, budget-only suffix exclusion, and failure boundary.
Closed validation rejects missing, reordered, rewritten, invented, duplicated,
unknown, or inconsistent directives. This slice does not render Markdown,
estimate or allocate output-contract tokens, select content, revisit retrieval,
load sources, build other sections or a packet, persist or mutate state, invoke
a model, or register context CLI behavior.

The `canonical_output_contract_section` version 1 serializer now maps every
required response element and prohibition one-to-one into separate immutable
item types in their existing canonical order. Each item retains its exact
source directive, identity, directive order, and section order. The complete
output-contract plan and its nested warnings and repository-evidence chain
remain unchanged, including every decision, exclusion, content value, line
range, estimator, estimate, total, remaining capacity, and failure boundary.
Closed validation rejects missing, reordered, rewritten, invented, duplicated,
unknown, or inconsistent serialized directives. Serialization adds no Markdown
rendering, output-contract token accounting, budgeting, selection, retrieval,
source loading, packet construction, persistence, mutation, model behavior, or
CLI registration.

The `canonical_context` version 1 serializer now establishes the smallest
closed, immutable structured context boundary over that completed output-
contract serialization. It carries the exact `SerializedOutputContractSection`
and therefore preserves every nested directive, warning, repository-evidence
object, decision, order, exclusion, content value, line range, estimator,
estimate, total, remaining-capacity, and failure value unchanged. Existing
failures pass through by identity. This boundary invents no human Markdown,
does not construct missing task, rules, architecture, or pattern sections or a
complete packet, and adds no token policy, source loading, persistence,
mutation, model behavior, or CLI registration.

The adjacent `context_task_section` version 1 planner creates the first missing
structured context section without changing that boundary. It accepts explicit
validated task text, extracts the exact existing `TaskClassification` from the
complete `SerializedContext` source chain, and preserves both with that source
in an immutable `task` plan. The
`canonical_context_task_section` version 1 serializer then projects the plan
unchanged into a canonical structured section. Existing failures pass through
by identity. These contracts add no interpretation, reclassification, token
estimation or selection, rendering, other section content, packet mutation,
persistence, model behavior, or CLI registration.

The `classified_task_mandatory_rules` version 1 planner now adds the first
deterministic mandatory-rules selection contract after that serialized task
section. It accepts the complete already-validated knowledge inventory,
preserves it and the task section unchanged, and selects only active mandatory
items. Populated stack, module, and artifact-type scopes are conjunctive;
resolved classification values must match, while `mixed`, `unknown`, or absent
classification values conservatively retain potentially applicable mandatory
items. Artifact targets match their exact symbolic value or an existing
stack-qualified suffix such as `angular_component`. Selected items use the
existing knowledge-precedence order. Deprecated and non-mandatory items remain
visible only in the preserved inventory. The adjacent
`canonical_mandatory_rules_section` version 1 serializer maps each selected
`KnowledgeItem` one-to-one and in plan order into a closed immutable structured
item. Every content, scope, provenance, status, date, and metadata value and the
complete plan, inventory, and task-section chain remain unchanged. Existing
failures pass through by identity. These contracts perform no date filtering,
semantic conflict resolution, token estimation or budgeting, packet assembly,
persistence, Markdown or JSON rendering, or CLI registration.

The `classified_task_architecture_constraints` version 1 planner selects only active
`architecture_decision` items from the preserved validated inventory, using the
same conservative classified-task scope matching and existing precedence order.
Decisions already emitted as mandatory rules are not duplicated, and their IDs
are exposed explicitly as `excluded_as_mandatory_rule_ids`. There is no fallback
to another kind, status, or source. The complete mandatory-rules section and
nested source chain remain unchanged. The adjacent
`canonical_architecture_constraints_section` version 1 serializer maps every
selected decision one-to-one and in plan order into a closed immutable item,
while preserving the exact mandatory-rule exclusion IDs and complete plan and
source chain. Existing failures pass through by identity. These contracts add
no validity-date evaluation, conflict resolution, token behavior,
approved-pattern selection, assembly, rendering, persistence, model invocation,
or CLI behavior.

The `explicit_intent_stack_approved_patterns` version 1 planner now consumes
that complete serialized architecture section, the complete validated pattern
inventory, explicit symbolic task intents, and explicit numeric project-stack
versions. It selects only `approved` patterns with an exact intent overlap and
compatible versions for every declared stack requirement. Every inventory
pattern receives an ordered decision with matched intents, per-stack evidence,
and all applicable closed exclusion reasons. Missing stacks, incompatible
versions, and unsupported constraints never match by fallback. The complete
inventory and source chain remain unchanged, and existing upstream failures
pass through by identity. This slice does not evaluate validity dates, load
pattern source files, estimate or budget tokens, assemble a packet, render,
persist, invoke a model, or register CLI behavior. The adjacent
`canonical_approved_patterns_section` version 1 serializer maps every selected
pattern one-to-one and in plan order into a closed immutable item. It preserves
the exact source `Pattern`, selection decision, every pattern field, one-based
section order, complete plan, inventory, and architecture source chain. Exact
`approved` status is the only approval evidence. It invents no rationale,
loads no source content, and adds no date, token, assembly, rendering,
persistence, model, or CLI semantics.

The `canonical_context_sections` version 1 aggregator now exposes the exact
seven serialized sections already reachable through that approved-pattern
source in canonical `ContextSectionIdentity` order. Its closed immutable result
preserves the complete `SerializedApprovedPatternsSection` and validates that
every ordered entry belongs to the same nested source chain. It reconstructs
and reserializes nothing, passes existing failures through by identity, and
adds no token behavior, source loading, validity-date behavior, approval
rationale, rendering, packet construction, persistence, model, or CLI
semantics.

ADR-0005 now makes the post-aggregation seam explicit:
`AggregatedContextSections` is the direct structured source for any future
renderer, so no behavior-free assembly wrapper is introduced. The older
`SerializedContext` → `ContextExplanation` → `StoredContextPacket` lineage
remains separate and unchanged; it is not silently upgraded into a complete or
rendered seven-section packet. Rendering representation, full-packet token
accounting, future persistence, model, and CLI interfaces remain unresolved.

ADR-0006 fixes only the next-step ordering: an exact renderer must be accepted
before full-packet token accounting, and that accounting must consume one
complete rendered representation while retaining its exact
`AggregatedContextSections` source. Existing section allocations and repository
estimates are not full-packet accounting and cannot establish another format's
budget fit. Renderer details, accounting interfaces, over-budget behavior,
persistence, explanation, model, and CLI integration remain unresolved.

ADR-0007 now selects human-readable Markdown as the first exact renderer
interface to specify. This narrows specification order only: the conceptual
packet outline is not promoted into an interface, no renderer or output is
introduced, and identity, version, output type, encoding, headings, item
projection, escaping, whitespace, separators, and empty-section behavior remain
unresolved. JSON remains a separate future renderer with separate accounting
evidence; all existing source, stored-packet, and integration constraints remain
unchanged.

ADR-0008 accepts `canonical_context_markdown` version 1 as the exact first
renderer interface. Its implementation maps one complete successful aggregate
directly to immutable Unicode `text/markdown` that retains that exact
aggregate; existing upstream failures pass through by identity. Exact headings,
item projections, literal fencing, LF whitespace, separators, final newline,
and empty sections are fixed. The interface emits no bytes and renders no token
or capacity evidence.

ADR-0009 now accepts `canonical_context_markdown_accounting` version 1 as the
representation-specific full-packet accounting interface. It supplies the exact
`RenderedContextMarkdown` to one Markdown estimator call, retains that object
and its aggregate as evidence, and derives the authoritative total context
maximum from the preserved source chain. A valid estimate produces exact
within-budget or exceeds-budget evidence; invalid estimator responses produce a
closed Markdown estimation failure, while existing upstream failures still pass
through by identity without estimator interaction. The interface uses Unicode
text and introduces no encoder, bytes, JSON behavior, mutation policy,
persistence, model invocation, or CLI behavior. The deterministic interface is
now implemented and tested at the application seam; a production Markdown
estimator adapter remains separate.

ADR-0010 now selects that production Markdown estimator as the next Phase 4
interface to specify. This work-order decision completes the existing Markdown
accounting seam before defining over-budget recovery or opening the independent
JSON renderer seam. It selects no tokenizer, algorithm, target-model
relationship, dependency, configuration, identity, exception policy, adapter,
or implementation. ADR-0009's exact-rendering evidence, one-call estimator
port, accounting outcomes, and upstream failure pass-through remain unchanged;
`exceeds_budget` still authorizes no mutation, and JSON still requires its own
direct aggregate projection and accounting evidence.

ADR-0011 now accepts the production adapter contract
`qwen35_27b_context_markdown_tokenizer` version 1. One eager, per-instance
Hugging Face tokenizer loaded from the exact local `Qwen/Qwen3.5-27B`
`tokenizer.json` artifact estimates the complete unchanged Unicode Markdown in
one encode call without added special tokens, truncation, or padding. The
artifact digest and `tokenizers==0.23.1` dependency are fixed; construction and
estimation are offline, fail explicitly, and perform no download or fallback.
The adapter preserves the exact rendered object and changes no ADR-0009
accounting outcome or failure ordering. It introduces no encoding or packet
bytes, mutation authority, JSON evidence, runtime wiring, or connection to the
separate version 1 stored-packet lineage. The adapter is now implemented and
tested directly through the existing Markdown estimator port and accountant.

ADR-0012 selects the response to a successful Markdown `exceeds_budget` result
as the next Phase 4 interface to specify. This is work order only: the existing
accounting evidence remains immutable and successful, and no truncation,
omission, reallocation, re-rendering, retry, mutation, persistence, runtime
wiring, JSON behavior, model invocation, or stored-packet lineage change is
authorized.

ADR-0013 accepts `fail_closed_context_markdown_budget_response` version 1 as
that response contract. A within-budget accounting result and every existing
upstream or Markdown estimation failure pass through unchanged by identity. A
successful over-budget accounting result produces one terminal typed failure
that retains that exact accounting object and all nested Markdown and aggregate
evidence. The responder performs one ordered dispatch with no collaborators,
retry, recovery, or content-changing authority. It is now implemented and
tested directly at the application seam. Runtime wiring, artifact provisioning,
configuration and CLI behavior, JSON, persistence, model invocation, and the
separate stored-packet lineage remain unchanged.

ADR-0015 now accepts and the code implements `canonical_context_json` version 1
as an exact independent JSON renderer. It projects the seven canonical section
values directly from one successful aggregate into compact deterministic
Unicode JSON text, preserves that exact aggregate by identity, and passes each
existing upstream failure through unchanged. The renderer does not consume or
produce Markdown rendering, accounting, or budget-response evidence and adds no
accounting, persistence, runtime, or stored-packet behavior.

ADR-0016 selects independent JSON full-packet accounting as the next Phase 4
interface to specify. This is work order only: no JSON accounting identity,
estimator seam, maximum traversal, outcome, failure, over-budget response, or
implementation is defined. The future contract must consume the complete exact
`RenderedContextJson`, retain that object and its exact aggregate by identity,
and obtain JSON-specific evidence for the entire accepted JSON text. ADR-0009
Markdown accounting and ADR-0013's terminal fail-closed response remain
unchanged. Recovery, retry, fallback, truncation, re-rendering, provisioning,
runtime wiring, configuration, CLI, persistence, model invocation, and the
separate stored-packet lineage remain deferred.

ADR-0017 accepts `canonical_context_json_accounting` version 1 as the exact
independent JSON full-packet accounting interface. One JSON-specific estimator
call measures the complete `RenderedContextJson.text`, including syntax,
escaping, compact separators, and final LF. Accounting and estimation-failure
evidence retain that exact rendering and its exact aggregate by identity, while
existing upstream failures bypass estimator interaction and pass through
unchanged. JSON types, validation, estimates, and budget outcomes remain
independent from ADR-0009 Markdown accounting; ADR-0013 remains terminal and
Markdown-only. The interface is now implemented and tested directly with a test
estimator. A production JSON estimator or adapter, over-budget response, runtime
wiring, provisioning, persistence, CLI/configuration behavior, retry, fallback,
recovery, mutation, re-rendering, model invocation, and lineage changes remain
deferred.

ADR-0018 selects a production JSON token-estimator adapter as the next Phase 4
interface to specify. This is work order only: no algorithm, tokenizer, target
model, artifact, dependency, identity, configuration, exception behavior,
adapter contract, or implementation is selected. The future contract must
satisfy the existing JSON-only port for the complete exact
`RenderedContextJson` and preserve that object by identity. It cannot reuse or
promote the Markdown adapter, implementation, identity, estimate, accounting,
or budget response. JSON over-budget behavior, provisioning, runtime wiring,
persistence, encoding, packet bytes, CLI/configuration behavior, recovery,
mutation, model invocation, and the separate stored-packet lineage remain
unresolved.

The transient `smc context` interface composes the completed production JSON
runtime. It requires an explicit local tokenizer path, at least one task
intent, and at least one project stack version; optional feature modules and
the candidate and token maxima remain explicit options. A within-budget result
writes the existing canonical JSON text directly to stdout. Existing upstream,
estimation, and over-budget failures emit no context and exit nonzero. The
command does not persist rendered JSON, connect it to `StoredContextPacket`
version 1, invoke a model, or introduce retry, fallback, recovery, truncation,
omission, or reallocation behavior.

Phase 4 is complete. Its closure audit confirms that the exact canonical JSON
is independently estimated and kept within the derived context budget by the
fail-closed response, required-rule evidence remains present in the seven
canonical serialized sections, and the resulting output is directly useful
without model invocation. An ID-based explanation command is not required by
those exit criteria and remains deferred pending an explicit rendered-JSON
persistence-lineage decision.

Phase 5 remains in progress. Its deterministic local `user_prompt_only`
foundation is complete through Slice 37: canonical suites, one production
OpenAI-compatible baseline path, immutable schema-version-3 trace and human-score
storage, human scoring and exact comparisons, authenticated scorer provenance,
and exclusive one-time local authentication-registry initialization are implemented.
The incremental contract history below starts with the bounded
`canonical_benchmark_task` version 1 domain contract; statements about future work
describe the boundary at that historical slice rather than the current repository.

The next bounded Phase 5 slice adds the immutable
`canonical_benchmark_retrieval_observation` version 1 contract and pure
`exact_benchmark_retrieval_scorer` version 1 implementation. Explicit observed
artifact paths, knowledge IDs, and approved-pattern IDs are compared only with
the task's expected evidence. Each of the five retrieval metrics preserves its
exact numerator and denominator identities and integer counts, including `0/0`
when optional ground truth is empty. No task loading, suite, persistence,
runner, report, CLI, model, context-token, Markdown, JSON-rendering, or Phase 4
behavior is connected.

The immutable `canonical_benchmark_suite` version 1 contract now provides the
smallest deterministic in-memory suite boundary over explicitly supplied
`BenchmarkTask` values. It requires a stable suite ID and non-empty membership,
rejects duplicate task IDs, orders tasks canonically by task ID, and preserves
every supplied task object, repository pin, and expected evidence unchanged.
It remains independent of retrieval scoring, Phase 4, Markdown, and both
context-rendering lineages, and adds no file encoding/loading, discovery,
persistence, runner, aggregation, report, CLI, model, context-token, or runtime
observation behavior.

The immutable `canonical_benchmark_retrieval_observation_set` version 1
contract adds the task-keyed in-memory observation boundary for one explicitly
supplied `BenchmarkSuite`. It requires exactly one unchanged explicit
`BenchmarkRetrievalObservation` for each suite task ID, rejects duplicate,
missing, and unknown task IDs, and uses canonical suite task order while
preserving the suite, tasks, repository pins, and expected evidence unchanged.
It performs no scoring or aggregation and adds no loading, discovery,
persistence, runner, report, CLI, model, context-token, runtime-observation,
Markdown, JSON-rendering, or Phase 4 behavior.

The deterministic in-memory `canonical_benchmark_retrieval_score_set` version
1 contract now applies the existing exact scorer independently to every
canonical task/observation pair. It preserves the complete observation set and
all nested suite, task, repository-pin, expected-evidence, binding, and
observation objects unchanged; emits exactly one task-keyed score per suite
task in canonical order; and retains every per-task scorer identity and exact
numerator/denominator evidence record. It adds no aggregation, averages,
floating-point values, thresholds, loading, discovery, persistence, runner,
report, CLI, model, context-token, runtime-observation, Markdown, JSON-rendering,
or Phase 4 behavior.

The deterministic in-memory
`canonical_benchmark_retrieval_micro_aggregation` version 1 contract now
provides the smallest exact suite-level interpretation of that score set. It
preserves the complete supplied score set and every nested object unchanged,
then sums task-level numerator and denominator counts independently for all
five retrieval metrics. Exact `0/0` evidence contributes `+0/+0`; no value is
invented and no task is silently removed. The contract adds no floating-point
values, macro averages, thresholds, loading, discovery, persistence, runner,
report, CLI, model, context-token, runtime-observation, Markdown,
JSON-rendering, or Phase 4 behavior.

The immutable in-memory
`canonical_benchmark_retrieval_aggregation_set` version 1 contract now binds a
non-empty explicitly supplied subset of those completed aggregations to the
four closed documented baseline identities. It rejects duplicate identities,
uses the documented A–D baseline order, and requires exact benchmark-suite
continuity while preserving every supplied aggregation, complete score set,
nested source object, and integer numerator and denominator unchanged. It does
not require all four baselines, compare them, calculate relative improvement,
define zero-denominator comparison semantics, add floating-point values or
thresholds, or introduce loading, discovery, persistence, runners, reports,
CLI, model, context-token, runtime-observation, Markdown, JSON-rendering, or
Phase 4 behavior.

The immutable `canonical_benchmark_retrieval_comparison_set` version 1 now
preserves the complete supplied aggregation set unchanged and emits every
unique unordered pair of explicitly supplied baselines in canonical A–D order;
a one-baseline set emits none. Each metric records both unchanged exact count
records, its approved direction, and an exact ordered-pair outcome. Positive
denominators are compared by integer cross multiplication. If either
denominator is zero, the outcome is `not_comparable`, without assigning a value
to the ratio. No percentage, relative improvement, floating-point value,
threshold, loading, persistence, runner, report, CLI, model, runtime,
context-token, Markdown, JSON-rendering, or Phase 4 behavior is introduced.

The immutable `canonical_benchmark_suite_json` version 1 document contract and
pure in-memory serializer now provide the exact task-file representation of one
explicitly supplied `BenchmarkSuite`. The projection uses the suite, task, and
expected-evidence contract field order; retains canonical task and evidence
order; emits compact ASCII-escaped JSON as UTF-8 with exactly one terminal LF;
and preserves the complete supplied suite and every nested object unchanged in
the result. Its identity and evidence are Phase 5-only and independent of
Markdown, all Phase 4 objects, and both context-rendering lineages. It adds no
loading, filesystem or package discovery, persistence, runner, report, CLI,
model, evaluation, runtime observation, retry, fallback, recovery, truncation,
omission, reallocation, stored-context, or explain-context behavior.

The immutable `canonical_benchmark_suite_json_decoder` version 1 result
contract and pure in-memory decoder now accept only explicitly supplied,
byte-exact canonical suite JSON. Success preserves the complete input bytes
unchanged and returns a validated `BenchmarkSuite`. Strict UTF-8 decoding is
approved for this slice only. BOM-prefixed input, malformed UTF-8, malformed
JSON, duplicate object keys, unsupported suite or task identities, schema
failures, and semantically equivalent noncanonical documents produce closed
deterministic failure evidence; noncanonical evidence also retains the exact
canonical replacement bytes. No input is normalized. The decoder remains
Phase 5-only and adds no loading, filesystem or package discovery, persistence,
runner, report, CLI, model, evaluation, context-token or runtime observation,
retry, fallback, recovery, truncation, omission, reallocation, stored-context,
explain-context, Markdown, or Phase 4 behavior.

The immutable `canonical_benchmark_suite_json_loader` version 1 result and
read-only filesystem loader now compose that decoder for exactly one explicitly
supplied absolute file path. The path may explicitly resolve through a symlink,
but its target must be a regular file. The loader performs a bounded raw-byte
read with a fixed 2 MiB maximum and verifies file identity, size, and modification
evidence before, during, and after reading. Missing, non-regular, inaccessible,
changed-during-read, and oversized inputs return closed failure evidence without
host exception text. A stable read returns the complete decoder success or
failure object unchanged, including all exact input and canonical-replacement
bytes. It adds no repository-root identity, scanning, discovery, persistence,
runner, report, CLI, model, evaluation, context-token or runtime observation,
retry, fallback, recovery, truncation, omission, reallocation, stored-context,
explain-context, Markdown, or context-rendering behavior.

The immutable deterministic `canonical_benchmark_task_preparation` version 1
contract now accepts one successful canonical loader result, one explicit task
ID, and one of the four existing baseline identities. It prepares one task,
not a whole suite: successful results preserve the complete loader bytes,
decoder result, suite, selected task, repository pin, and expected evidence by
identity. Decoder failures pass through unchanged, while an unknown task ID
returns closed evidence with all available IDs in canonical suite order. The
contract does not execute a baseline or model and adds no repository checkout,
discovery, additional loading, context construction, runner configuration,
observation, persistence, trace, report, CLI, retry, fallback, recovery,
truncation, omission, reallocation, stored-context, explain-context, Markdown,
or rendering behavior.

The immutable deterministic
`canonical_user_prompt_only_baseline_input_preparation` version 1 result now
accepts that existing preparation boundary and, for exactly a successful
`user_prompt_only` preparation, exposes only the unchanged
`BenchmarkTask.prompt`. The complete loader bytes, decoder result, suite,
selected task, repository pin, expected evidence, and baseline identity remain
available through the unchanged source preparation. Other successful baseline
identities return closed unsupported-baseline evidence; upstream task-selection
and decoder failures pass through unchanged. It permits no system prompt,
repository content, or other context. Executable-runner settings and all
execution, model, checkout, discovery, additional loading, persistence, trace,
report, CLI, retry, fallback, recovery, truncation, omission, reallocation,
stored-context, explain-context, Markdown, and rendering behavior remain absent.

The adjacent immutable deterministic
`canonical_user_prompt_only_run_specification` version 1 result now describes
exactly one future invocation from that successful baseline input. It pins
`unsloth/Qwen3.8-27B-NVFP4` weights at immutable Hugging Face revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`, independently of the existing
tokenizer digest. Its only message has role `user` and the exact unchanged
baseline input as content; absent system input is represented explicitly as
`system_prompt: null` and by having no system-role message. Generation is
closed to greedy decoding, thinking enabled, and at most 32,768 new tokens.
Any other well-formed runner configuration returns closed
`unsupported_configuration` evidence, while baseline-input, task-preparation,
and decoder failures pass through unchanged. The native 262,144-token model
context remains checkpoint metadata rather than a run override. Provider,
transport, adapter mapping, tokenizer and chat-template execution,
context-window enforcement, timeouts, hardware, dtype or quantization,
batching, stop-token mechanics, output capture, and all model execution remain
future runtime behavior. This slice adds none of the previously excluded
checkout, discovery, loading, context, persistence, trace, report, CLI, retry,
fallback, recovery, truncation, omission, reallocation, stored-context,
explain-context, Markdown, or rendering behavior.

The adapter-neutral `canonical_user_prompt_only_invocation_result` version 1
contract now executes exactly one successful canonical run specification
through an injected runner port. The port receives that exact specification
and returns immutable source evidence plus exact raw generated text. Success
preserves the complete run-specification and preparation chain by identity.
Runner exceptions and inconsistent, missing, invalid, or empty returned output
become closed failures without exception details; every existing upstream
failure bypasses runner access and passes through by identity. Runtime/provider
identity and version, elapsed time, token counts, and stop reasons remain future
observations. Only a deterministic in-memory test double exercises this seam;
no production adapter, model, weights, tokenizer, transport, persistence,
trace, report, CLI, context, retry, fallback, or recovery behavior is added.

The immutable `canonical_user_prompt_only_invocation_result_set` version 1
contract now binds exactly one successful canonical invocation result to every
task of one explicitly supplied `BenchmarkSuite`. Bindings derive task identity
from the preserved result source chain, reject duplicate, missing, unknown,
mismatched, and disconnected evidence, and are reordered to the suite's
canonical task order. Every chain must preserve the supplied suite and matching
task objects, the `user_prompt_only` baseline, and the exact immutable
`unsloth/Qwen3.8-27B-NVFP4` checkpoint revision. The set retains all existing
invocation, run-specification, preparation, loader-byte, decoder, task,
repository-pin, and expected-evidence objects by identity. Runner failures are
reserved for a later execution-attempt set; runtime identity, elapsed time,
token counts, and stop reasons remain future observations. Construction is
purely in memory and never invokes a runner.

The adjacent immutable `canonical_user_prompt_only_execution_attempt_set`
version 1 contract now binds exactly one already-created boundary-crossing
invocation result to every task of one explicitly supplied `BenchmarkSuite`.
An attempt is exactly either a `UserPromptOnlyInvocationSuccess` or a sanitized
`UserPromptOnlyInvocationFailure`; upstream run-specification, baseline-input,
task-preparation, decoder, and loader failures remain outside the set because
they did not cross the runner boundary. Version 1 uses the suite task ID as its
only attempt key and introduces no separate attempt identity. It derives that
key from each result's preserved selected-task chain, rejects duplicate,
missing, unknown, mismatched, noncanonical, and disconnected evidence, and
exposes the unchanged attempts in canonical suite task order. Every chain must
preserve the exact supplied suite and matching task objects, the
`user_prompt_only` baseline, and `unsloth/Qwen3.8-27B-NVFP4` weights at revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`. Construction is purely in memory
and invokes no runner. Runtime identity, elapsed time, token counts, stop
reasons, and other future observations remain separate from execution-attempt
evidence. The existing Qwen3.5 tokenizer-estimator contracts remain unchanged;
their migration to a confirmed Qwen3.8 tokenizer artifact and exact artifact
digest remains a separate architectural decision.

The immutable `canonical_user_prompt_only_runtime_observation` version 1
contract now adds the single-attempt observation boundary without invoking a
runner or inspecting the environment. It retains one already-created
`UserPromptOnlyTaskExecutionAttempt` and all explicitly supplied runtime,
elapsed-time, token-count, and termination evidence by identity. Both successful
and sanitized failed attempts are supported, while upstream failures remain
outside the boundary and no separate attempt ID is introduced.

The contract records only observable OpenAI-compatible evidence: the protocol,
API-reported `vllm` identity, and either a matching runtime version plus complete
opaque `system_fingerprint` or a closed unavailable reason. It infers no provider
identity. Elapsed time is supplied caller-observed monotonic duration in integer
milliseconds. Available token counts come only from the complete API `usage`
triple, must satisfy exact total consistency and the run's generation bound, and
retain tokenizer identity as `unavailable_from_api`; no tokenizer is invoked.
Termination is closed to `stop` and `length` with null additional stop detail,
and `length` remains compatible with a successful non-empty output. Missing or
failed-attempt evidence uses explicit closed reasons, while inconsistent,
partial, noncanonical, out-of-bound, or outcome-incompatible evidence is
rejected. No filesystem or model access, persistence, trace storage, report, or
CLI behavior is added.

The immutable `canonical_user_prompt_only_runtime_observation_set` version 1
contract now completes the task-keyed in-memory observation boundary over one
already-created canonical execution-attempt set. It derives each version 1 key
from the observation's preserved source attempt, requires exactly one
observation per attempt, rejects duplicate, missing, unknown, mismatched,
noncanonical, and disconnected evidence, and exposes the unchanged observations
in canonical attempt-set task order. The supplied attempt set, every task
attempt, every observation, and all nested evidence remain identity-preserved.
The set accepts both successful and sanitized failed attempts and adds no runner,
timing, tokenization, filesystem or model access, aggregation, persistence,
trace storage, report, or CLI behavior.

Subsequent Phase 5 slices complete the `user_prompt_only` suite orchestration,
canonical trace-set JSON, immutable SQLite persistence and diagnostics, benchmark-run
CLI, completed human-scoring-sheet ingestion and storage, human-only reporting, exact
aggregation and comparison, local human-scorer authentication, canonical immutable
scorer provenance, provenance reporting, and the ADR-0040 registry initializer. All of
those boundaries preserve the exact `unsloth/Qwen3.8-27B-NVFP4` weights identity at
revision `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` and sanitize credential, path,
filesystem, adapter, and host evidence.

ADR-0041 keeps Phase 5 open until one accepted real-work suite produces comparable
evidence under all four documented baselines. ADR-0042 through ADR-0044 now fix the
separate AGENTS.md, manually selected files, and SMC context-JSON authorities and
lineages. Their first additive input-preparation slices are implemented:
`canonical_agents_md_baseline_input_preparation` version 1 reads only a stable bounded
root `AGENTS.md` from the pinned repository; the canonical manual-selection manifest and
`canonical_manually_selected_files_baseline_input_preparation` version 1 preserve
curator order and exact bounded UTF-8 files; and
`canonical_smc_context_baseline_input_preparation` version 1 accepts only the exact
within-budget Phase 4 `RenderedContextJson.text` for the same task and repository
revision. Its canonical caller-owned SMC context plan, byte-exact decoder, stable bounded
explicit-path loader, whole-suite reconciliation, checkout/completed-scan binding, and
composition into the unchanged Phase 4 JSON use case are implemented. None is a
`user_prompt_only` compatibility mode, and existing version 1 traces,
sheets, provenance, schema, commands, and output remain unchanged.

The additive `canonical_contextual_baseline_run_specification` version 1 and the
ADR-0045 production contextual runner mapping are implemented for baselines B–D. The run
specification retains each separate input lineage and reuses only the
exact immutable checkpoint and deterministic generation configuration, and emits exactly
one system message with the baseline input followed by one user message with the
unchanged task. The sibling OpenAI-compatible adapter preserves those messages exactly
while retaining the existing endpoint, response-admission, runtime-evidence, take-once,
and sanitized-failure semantics without widening `user_prompt_only`. ADR-0046 and
`canonical_contextual_baseline_invocation_result` version 1 add one shared B–D executor
and exact success or sanitized failure while retaining each distinct preparation lineage.
ADR-0047 adds the separate canonical contextual task-attempt, attempt-set,
runtime-observation, and observation-set lineage while reusing only neutral observed
runtime value types; complete sets retain every suite task in canonical order. ADR-0048
adds sequential B–D suite orchestration through a task-input preparation seam, immediate
take-once evidence consumption, fail-closed chain handling, and one complete canonical
observation set without checkout or run-ID ownership. Additive immutable trace
construction now binds explicit run IDs to complete homogeneous contextual trace sets
without entering the user-prompt-only family. ADR-0049's three baseline-specific compact
UTF-8/LF JSON documents are now implemented with exact B/C/D input lineage, shared
invocation/runtime evidence, typed path-free decoded projections, canonical byte
round-trips, and sanitized failures. ADR-0050 allocates additive benchmark SQLite schema
version 4, one immutable document table per contextual identity, and an application-owned
byte-document storage seam. That migration, diagnostics extension, fixed-table SQLite
adapter, and storage coordinator are now implemented with exact-byte idempotency and typed
decoded lookup evidence. ADR-0051's
additive path-free `benchmark run-contextual` B–D interface is now implemented with exact
manifest/plan/tokenizer ownership, current-checkout continuity, complete trace persistence,
and unchanged `benchmark run` behavior. ADR-0052 is also implemented as a separate
baseline-aware contextual human-scoring lineage: exact decoded traces produce editable
task/result sheets without copying contextual input evidence; authenticated-only submission
atomically stores completed bytes and baseline/run-owned scorer provenance in additive
benchmark schema version 5; and separate path-safe CLI commands generate sheets, submit
them, and report provenance. Existing user-prompt-only documents, commands, unattributed
rows, authentication, and registry behavior remain unchanged. ADR-0053 adds score-only
contextual reports and exact contextual aggregations keyed by baseline and run, then uses
the unchanged user-prompt-only aggregation or a contextual aggregation as ordered sources
for exact cross-baseline comparison. Complete-suite, checkpoint, task-count, rubric-order,
and denominator equality are required; the same run ID remains valid across distinct
baseline namespaces. Deterministic comparison reporting adds no calculation or persisted
authority, and scorer provenance is never joined to score output. The four additive CLI
commands reuse exit-code families 8 through 11. Empirical model runs remain Phase 5 work,
and local contract completeness alone authorizes no coding execution.

The `canonical_context_explanation` version 1 explainer now establishes the
smallest closed, immutable structured explanation boundary over that exact
`SerializedContext`. The context's complete nested chain already carries the
documented included items, source provenance, lexical scores and reasons,
token estimates, hard-filter policy effects, alternatives excluded by hard
filters or budget, directives, and all upstream evidence. The explainer
preserves the source context unchanged and passes existing failures through by
identity. It adds no explanation prose or duplicate projection, changes no
retrieval or context decision, loads no source, and adds no rendering,
persistence, mutation, model behavior, or CLI registration.

The `canonical_stored_context_packet` version 1 contract now establishes the
narrowest documented stored-context boundary over that exact
`ContextExplanation`. Its closed immutable `StoredContextPacket` preserves the
complete explanation and every nested source object unchanged, while existing
failures pass through by identity. It defines only a canonical storable payload.
ADR-0004 assigns each persisted packet to one `TaskSession`, limits a session
to one replaceable packet, and uses the owning `TaskSession.id` as both packet
identity and lookup evidence. The architecture names SQLite for context packets
and the read-only application seam accepts that session id. It returns either
the exact stored packet object or an explicit typed `not_found` result carrying
the same session id; adapter-facing `None` is not exposed to callers. The
architecture does not yet specify duplicate-payload behavior, timestamps,
lifecycle, retention, cleanup, schema, migration, adapter, or CLI behavior. The
write-only application port and coordinator replace a
successfully built packet under the supplied session id and return that exact
packet unchanged; upstream packet-build failures pass through by identity
without a port call. A narrow application use case composes the existing
builder and coordinator from an explanation result and session id without
adding policy. These slices add no production adapter, schema, migration,
persistence metadata, or persistence-failure policy; rendering, source loading,
model behavior, and context CLI registration also remain absent. The accepted
interfaces and remaining constraints are recorded in
[`ADR-0004`](docs/adr/ADR-0004-stored-context-packet-identity.md).

The accepted Phase 0/1 architecture and issue plan is recorded in
[`docs/13-phase-0-1-plan.md`](docs/13-phase-0-1-plan.md).
