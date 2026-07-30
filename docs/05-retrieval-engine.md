# 05 — Retrieval Engine

## 1. Objective

Select the smallest set of high-quality evidence required for the task.

## 2. Retrieval pipeline

```mermaid
flowchart LR
    T[Task] --> C[Task classification]
    C --> G[Candidate generation]
    G --> F[Hard filters]
    F --> S[Hybrid scoring]
    S --> R[Reranker]
    R --> D[Diversity and budget selection]
    D --> E[Explanation]
```

## 3. Task classification

Initial task dimensions:

- stack: Angular, Spring, PostgreSQL, mixed
- intent: create, modify, debug, refactor, review, explain
- artifact target: component, service, controller, repository, migration
- feature module
- risk: low, medium, high

Classification may use rules first and LLM second.

### 3.1 Initial deterministic Phase 3 slice

The first Phase 3 slice implements only rule-first classification. It accepts
validated task text and an optional catalog of known feature-module names. It
has no ports, filesystem access, repository mutation, model call, or CLI
registration.

Rules and precedence:

1. stack keywords and stack-specific artifact targets contribute stack matches;
   more than one matched stack produces `mixed`
2. the earliest matching intent term is primary; other matched intents remain
   visible through an ambiguity reason
3. the earliest matching artifact-target term is primary; other matched targets
   remain visible through an ambiguity reason
4. feature modules are case-insensitively matched only against the supplied
   catalog; zero or multiple matches remain unresolved
5. risk is `high` for security, privacy, financial, or migration scope; then
   `medium` for mixed-stack work, changing intents, or unresolved intent; review
   and explanation are otherwise `low`

Reason codes are closed domain values and explanations use deterministic
ordering by dimension, code, matched terms, and detail. Unknown and ambiguous
outcomes are explicit rather than being passed to an LLM. This slice does not
generate candidates, filter or score evidence, use embeddings or a reranker,
build a context packet, or register `smc context`.

## 4. Candidate generation

Candidate sources:

- lexical search
- embedding similarity
- same-module graph neighbors
- symbol references
- approved pattern intents
- applicable knowledge metadata
- Git co-change edges

### 4.1 Initial deterministic lexical slice

The initial candidate-generation slice uses only validated task text, the
completed task classification, and immutable `RepositoryArtifact` values already
loaded from an index. It has no filesystem, persistence, CLI, model, embedding,
or graph dependency.

Tokenization is case-insensitive and boundary-aware across path separators,
punctuation, underscores, and camel case. Exact normalized tokens are matched
against repository-relative path, artifact type, language, and symbol metadata.
Common grammatical task words are excluded. Substrings are not matches, so
`customer` does not match `customization`.

Candidate evidence uses closed reason codes for:

- normalized task-text token matches
- classified feature-module token matches
- classified artifact-target token matches
- classified stack token matches

Each reason records exact matched terms and metadata fields. Reasons and
candidates have canonical ordering, independent of artifact input order.
Outcomes distinguish `matches`, `empty_index`, and `no_match`.

This stage deliberately returns matching mock, test, generated, deprecated, and
forbidden artifacts. It does not evaluate production-pattern eligibility.
Those decisions belong to later hard filters. It also does not score, rank,
truncate, diversify, or select candidates.

## 5. Hard filters

Before scoring, reject candidates when:

- generated and not explicitly requested
- mock/demo/Storybook for production implementation
- deprecated without historical request
- forbidden by policy
- outside allowed repository scope
- incompatible stack version
- duplicate content

Hard filtering is more important than reranking.

### 5.1 Initial deterministic repository-artifact slice

The initial hard-filter slice consumes completed task classification, a lexical
candidate-generation result, and the same already indexed `RepositoryArtifact`
values used by generation. Candidate identity and provenance must resolve
exactly to those artifacts. The service has no filesystem, persistence, CLI,
model, embedding, graph, or source-mutation dependency.

The centralized policy applies these deterministic rules before any score:

1. production artifacts with `approved`, `approved_candidate`, or `neutral`
   quality pass unless retained classification evidence identifies a safety
   signal
2. migration artifacts pass only when task classification explicitly identifies
   a migration target
3. test, mock, demo, Storybook, generated, configuration, documentation, and
   unknown roles are excluded
4. `discouraged`, `forbidden`, and `unknown` quality is excluded
5. mock, demo, Storybook, generated, test, or deprecated classification evidence
   is excluded even when a manual override changed role or quality

The current task taxonomy has no explicit test, generated-source, historical,
configuration, or documentation scope. Raw task wording therefore cannot bypass
those filters. A future slice must add and validate such task dimensions before
any corresponding exception is allowed. Deprecated artifacts remain excluded
until historical intent is represented explicitly.

Every generated candidate receives an immutable `included` or `excluded`
decision with closed reason codes and canonical ordering. Excluded candidates
retain their complete lexical identity, provenance, and match evidence, making
unsafe high-match artifacts visible without allowing them into later scoring.

This slice does not evaluate production-pattern eligibility and does not score,
rank, truncate, diversify, select, build context, create retrieval traces, or
register `smc context`.

## 6. Hybrid score

Suggested initial formula:

```text
final =
  0.25 semantic
+ 0.20 lexical
+ 0.20 graph proximity
+ 0.20 quality
+ 0.10 task intent match
+ 0.05 recency
```

For approved patterns, quality may boost the score above ordinary files.

For forbidden artifacts, final score is irrelevant because they are filtered first.

### 6.1 Initial deterministic lexical-scoring slice

The initial scoring slice consumes the complete repository-candidate hard-filter
result and performs no additional repository, filesystem, persistence, or task
lookup. It preserves every filter decision in canonical candidate identity
order.

Included candidates receive integer points only from lexical evidence already
recorded during candidate generation:

| Component | Points per matched term-field occurrence |
| --- | ---: |
| task-text match | 4 |
| feature-module match | 3 |
| artifact-target match | 2 |
| stack match | 1 |

An occurrence is one exact normalized term matched in one metadata field. Each
immutable component records its closed component code, source candidate-reason
code, complete matches, unit weight, occurrence count, and points. The score
total is validated as the sum of component points. Score decisions use closed
reasons for an included candidate being scored or a hard-filtered candidate
remaining unscored.

Excluded candidates retain the complete filter and lexical decision but have no
score. They cannot be restored by lexical evidence. The result preserves
`matches`, `empty_index`, and `no_match` source outcomes.

This slice is not the hybrid score above: it introduces no semantic similarity,
graph proximity, quality boost, task-intent score, recency, Git history, or
reranker. It also does not rank, reorder by score, truncate, diversify, select,
persist retrieval traces, build context, or register `smc context`.

### 6.2 Initial deterministic lexical-ranking slice

The initial ranking slice consumes the complete lexical-score result without
performing repository, filesystem, persistence, or task lookup. It ranks only
`scored` decisions, which the score contract restricts to included hard-filter
decisions.

Ranking uses this total order:

1. descending lexical score total
2. ascending candidate source
3. ascending candidate identity value
4. ascending normalized repository-relative provenance path

Ranks are contiguous integers starting at one. Each immutable ranked decision
uses the closed `scored_candidate_ranked` reason and records the closed
`canonical_candidate_key` tie-breaker code. Recording the tie-breaker on every
ranked decision makes the ordering contract explicit even when totals differ.

Excluded candidates remain complete, visible decisions after the ranked set.
They use the `unranked` disposition and `hard_filter_excluded` reason and cannot
receive a rank or tie-breaker. Their own order remains the canonical candidate
order. `matches`, `empty_index`, and `no_match` source outcomes pass through
unchanged.

This is ordering, not selection: it does not truncate, diversify, select, or
rerank candidates. It adds no semantic similarity, graph proximity, quality
boost, task-intent score, recency, Git history, embedding, or LLM signal, and
does not persist retrieval traces, build context, or register `smc context`.

### 6.3 Initial deterministic retrieval-explanation slice

The initial explanation slice consumes the five completed deterministic
results: task classification, lexical candidate generation, repository hard
filtering, lexical scoring, and lexical ranking. It performs no task,
repository, filesystem, persistence, or source lookup and makes no retrieval
decision.

The immutable trace retains each complete result and adds one stage explanation
for each result. Stage, outcome, and reason values are closed codes. Stages use
pipeline order, classification is explicitly `completed`, and every retrieval
stage explicitly records `matches`, `empty_index`, or `no_match`.

Contract validation proves that:

- filtering preserves every generated candidate in canonical candidate order
- scoring preserves every hard-filter decision
- ranking preserves every lexical-score decision even though ranked inclusions
  precede canonically ordered exclusions
- all retrieval stages preserve the same source outcome
- the five explanations are complete and canonically ordered

Construction does not rescore or rerank, restore exclusions, truncate,
diversify, select, build context, mutate source, register `smc context`, or
persist a trace. Semantic, graph, quality, intent, recency, Git-history,
embedding, reranker, and LLM signals remain outside this slice.

### 6.4 Deterministic retrieval-explanation output contract

The output builder consumes only a validated
`RepositoryCandidateRetrievalTrace`. It retains the complete trace and exposes
the overall outcome, canonical stage explanations, ranked included candidates,
and visible excluded candidates as explicit fields.

Candidate views wrap complete lexical-rank decisions rather than reducing them
to paths or scores. Closed output and reason codes distinguish a preserved
ranked inclusion from a preserved hard-filter exclusion. Included views retain
the trace's rank order; excluded views retain its canonical unranked order.
Validation requires both views together to preserve every ranking decision
exactly once and rejects missing, reordered, altered, or reclassified outputs.

Construction is a read-only in-memory projection. It performs no lookup,
filtering, scoring, reranking, truncation, diversification, selection, context
construction, persistence, source mutation, or CLI registration. It introduces
no semantic, graph, quality, intent, recency, Git-history, embedding, reranker,
or LLM signal.

### 6.5 Deterministic retrieval-failure output contract

The adjacent failure builder consumes only a closed reason code plus optional
structured evidence that is already safe to expose. It derives the broader
failure code, failed pipeline stage, and fixed explanation; callers cannot
supply exception text or another free-form diagnostic message.

The initial reasons correspond to existing deterministic validation
boundaries: invalid task text, duplicate indexed artifact identities, a
candidate missing from the supplied artifact index, and candidate provenance
that conflicts with its indexed artifact. Evidence is limited to the existing
candidate identity contract and normalized project-relative paths. Paths are
canonicalized by the builder and validated against absolute, parent-relative,
Windows-separated, duplicate, and otherwise non-normalized values.

`failed` is deliberately separate from `matches`, `empty_index`, and
`no_match`. An empty index or a valid query with no lexical match still produces
a normal complete trace and retrieval explanation.

The builder is a read-only in-memory projection. It does not catch exceptions,
read repositories or the filesystem, persist failures, restore exclusions,
rescore, rank, rerank, truncate, diversify, select, construct context, mutate
source, or register a CLI command. It adds no semantic, graph, quality, intent,
recency, Git-history, embedding, reranker, or LLM signal.

### 6.6 Deterministic in-memory retrieval-flow coordinator

The coordinator is the narrow composition boundary over the seven completed
lexical services. Given task text, validated indexed artifacts, and an optional
validated feature-module catalog, it runs classification, candidate generation,
hard filtering, lexical scoring, lexical ranking, trace construction, and
explanation construction in that order.

The return type is explicitly the existing retrieval explanation or retrieval
failure contract. Matches, an empty index, and no lexical match are successful
explanations with their complete five-stage trace. Invalid task text, duplicate
indexed identities, a missing candidate artifact, and candidate provenance
disagreement map to their existing closed failure reasons. Other validation or
programming errors are not caught or relabeled.

Duplicate and reconciliation checks are deterministic and expose only existing
candidate identities and normalized repository-relative paths. The coordinator
does not retain exception messages or tracebacks and performs no filesystem or
repository lookup.

Execution is read-only and in-memory. The coordinator does not persist output,
register `smc context`, build context, truncate, diversify, select, rerank,
mutate source, or add semantic, graph, quality, intent, recency, Git-history,
embedding, reranker, or LLM signals.

### 6.7 Deterministic ranked-candidate selection

The selector consumes the coordinator's existing explanation-or-failure result
and an explicitly validated strict positive maximum included-candidate count.
For a successful explanation it returns an immutable selection containing the
complete source explanation, its unchanged outcome, the bounded prefix of
ranked inclusion outputs, and every hard-filter exclusion unchanged.

The prefix operation is the only new decision. Selected candidates keep their
complete existing lexical-rank decisions and original ranks; the selector does
not reorder, renumber, rescore, or reconstruct them. A maximum larger than the
ranked set selects all ranked inclusions. Valid `empty_index` and `no_match`
explanations remain successful results with empty selections. An existing
retrieval failure is returned as the same object without reclassification.

Execution is read-only and in-memory. Selection does not construct context,
read file contents, persist output, register `smc context`, diversify, rerank,
mutate source, or introduce semantic similarity, graph proximity, recency, Git
history, quality boosts, embeddings, or an LLM.

### 6.8 Deterministic repository context-input planning

The planner consumes the selector's existing selection-or-failure result. For
a successful selection it returns an immutable metadata-only plan containing
the complete source selection, its unchanged outcome, an ordered input
projection for every selected candidate, and every hard-filter exclusion
unchanged.

Planned input order is exactly selected lexical-rank order. Each input preserves
the existing candidate identity, full indexed provenance, original lexical
rank, and existing inclusion reason. No path, artifact type, language, symbol,
rank, or reason is inferred, normalized again, reordered, or recomputed.
`empty_index` and `no_match` remain successful empty plans. An existing
retrieval failure is returned as the same object without reclassification.

Execution is read-only and in-memory. Planning does not read file contents,
estimate or allocate tokens, render context, persist output, register
`smc context`, diversify, rerank, mutate source, or introduce semantic
similarity, graph proximity, recency, Git history, quality boosts, embeddings,
or an LLM.

### 6.9 Deterministic repository context-input content loading

The loader consumes the planner's existing plan-or-retrieval-failure result and
an explicit repository-content application port. For each successful plan it
requests only the normalized repository-relative paths already present in the
plan, in exact planned lexical-rank order. Each returned input preserves the
complete planned input, candidate identity, indexed provenance, original rank,
inclusion reason, and every hard-filter exclusion unchanged.

The filesystem adapter resolves each requested path beneath one canonical
repository root and returns its complete UTF-8 text. Repository escapes,
resolved-path disagreement, missing paths, non-files, unreadable inputs,
invalid UTF-8, and file identity or size changes during the read become closed
deterministic failures. Host exception text and absolute paths are not exposed.
The application also rejects inconsistent path evidence from any port
implementation. Loading stops at the first failure rather than skipping an
input or returning partial success.

`empty_index` and `no_match` remain successful empty loaded-input results
without port calls. An existing retrieval failure is returned as the same
object without reclassification.

Execution is read-only. Loading does not estimate or allocate tokens, choose
excerpts or representations, render context, persist output, register
`smc context`, diversify, rerank, mutate source, or introduce semantic
similarity, graph proximity, recency, Git history, quality boosts, embeddings,
or an LLM.

### 6.10 Deterministic repository context-input token estimation

The estimator service consumes the loader's existing
loaded-input-or-failure result through an explicit application port. Existing
retrieval and content-loading failures are returned as the same objects. For a
successful loaded result, the service calls the adapter once per input in exact
loaded order and returns an immutable estimate projection that preserves the
complete loaded result, content, identity, provenance, lexical rank, inclusion
reason, and every hard-filter exclusion unchanged.

The initial versioned adapter estimates `ceil(UTF-8 byte length / 4)` under the
identity `utf8_bytes_ceiling_divided_by_four` version `1`; empty content is zero.
Adapter results repeat estimator identity, candidate identity,
repository-relative path, one-based order, and exact content. The application
rejects any mismatch, plus missing, negative, boolean, or other non-integer
estimates, under closed deterministic failure codes. Estimation stops at the
first failure rather than omitting inputs or returning partial success.

`empty_index` and `no_match` remain successful empty estimated-input results
without adapter calls. Estimation is read-only and in-memory. It does not
allocate section budgets, truncate content, select excerpts or representations,
render context, persist output, register `smc context`, diversify, rerank,
mutate source, or introduce semantic similarity, graph proximity, recency, Git
history, quality boosts, embeddings, a reranker, or an LLM.

### 6.11 Deterministic repository context-input token accounting

The accounting service consumes the estimator's existing
estimated-input-or-failure result and an explicit strict positive
maximum-context-token value. Existing retrieval, content-loading, and
token-estimation failures are returned as the same objects. For a successful
estimated result, the service returns an immutable projection preserving the
complete source result, estimator identity, retrieval outcome, exact input
order, content, identity, provenance, lexical rank, inclusion reason, every
individual estimate, and every hard-filter exclusion unchanged.

The total is the exact sum of the existing non-negative estimates. Totals less
than or equal to the maximum produce `within_budget` plus exact remaining
tokens; larger totals produce `exceeds_budget` plus exact excess tokens.
Validation closes over the source evidence and rejects inconsistent totals,
fit evidence, identities, ordering, exclusions, or disconnected results.
`empty_index` and `no_match` produce zero-total within-budget results.

Accounting is read-only and in-memory. It does not allocate section budgets,
truncate content, omit inputs, select excerpts or representations, render
context, persist output, register `smc context`, diversify, rerank, mutate
source, or introduce semantic similarity, graph proximity, recency, Git
history, quality boosts, embeddings, a reranker, or an LLM.

### 6.12 Deterministic whole-input budget selection

The budget selector consumes the accountant's existing
accounting-or-failure result. Retrieval, content-loading, and token-estimation
failures are returned as the same objects. A successful result preserves the
complete accounting object, estimator identity, source outcome, maximum,
total, accounting fit evidence, every input and estimate, and every hard-filter
exclusion unchanged.

Within budget, all inputs are admitted. Over budget, the selector walks the
existing lexical order once and admits only the longest prefix whose exact
estimates fit the maximum. The first non-fitting input and the complete suffix
become explicit immutable budget exclusions. This remains true when a later
input would fit independently or has a zero estimate. If the first input
exceeds the maximum, no input is admitted. No input is split, truncated,
rewritten, or reordered.

The result reports exact admitted and excluded token totals and the exact
remaining capacity after admission. Validation recomputes the prefix boundary,
suffix evidence, totals, continuity, identities, orders, estimates, and source
connections. `empty_index` and `no_match` remain successful empty selections
with the complete maximum remaining.

Selection is read-only and in-memory. It does not allocate section budgets,
choose excerpts or representations, render or persist context, register
`smc context`, diversify, rerank, mutate source, or introduce semantic
similarity, graph proximity, recency, Git history, quality boosts, embeddings,
a reranker, or an LLM.

### 6.13 Deterministic repository context-input application use case

The end-to-end application use case accepts explicit task text, already indexed
repository artifacts, known feature modules, strict positive candidate and
context maxima, and the existing content-reader and token-estimator ports. It
first delegates the task, artifacts, and known modules unchanged to the lexical
repository-candidate retrieval coordinator. It then delegates that exact result
and both maxima to the completed repository context-input pipeline coordinator.
The final pipeline result is returned directly.

Successful results therefore preserve the complete task classification,
candidate generation, hard filtering, lexical scoring and ranking, explanation,
bounded candidate selection, planning, loading, estimation, accounting, and
whole-input selection source chain. Hard-filter and budget exclusions remain
complete and ordered. Existing retrieval, loading, and token-estimation
failures are not reclassified or reconstructed. `empty_index` and `no_match`
remain successful empty final selections with the complete context maximum
remaining.

The use case introduces no retrieval or budgeting policy, partial success,
input reordering, content splitting or truncation, section budgets,
representations, excerpts, rendering, persistence, source mutation,
diversification, reranking, semantic similarity, graph proximity, recency, Git
history, quality boosts, embeddings, a reranker, an LLM, or CLI registration.

## 7. Diversity

Do not return ten similar components.

Prefer a balanced set:

- target file
- one adjacent dependency
- one approved pattern
- relevant rules
- architecture decision
- test or migration only when task requires it

## 8. Exclusion reporting

High-scoring excluded artifacts must be visible in the explanation.

Example:

```text
Excluded CustomerTableMockComponent:
- semantic score: 0.93
- role: mock
- reason: mock artifacts cannot be production patterns
```

This directly addresses the wrong-example problem.

## 9. Deterministic evaluation mode

The retrieval engine must support:

```bash
smc context "task" --no-llm
```

This allows evaluation of retrieval quality independently from model quality.

## 10. Acceptance criteria

- mock artifacts never appear as production patterns
- retrieval explanation lists scores and filters
- repeated runs are stable for unchanged inputs
- context selection respects token budget
- retrieval can run without vLLM
