# 02 — Domain Model

## 1. Task

```yaml
id: task_01J...
text: Add server-side filtering to customer table
repository_id: repo_customer_portal
mode: context_only
created_at: 2026-07-24T20:00:00Z
constraints:
  max_context_tokens: 10000
  allowed_scopes:
    - frontend
    - backend
```

Fields:

- `id`
- `text`
- `repository_id`
- `mode`: `context_only`, `plan`, `execute`, `review`
- `constraints`
- `status`
- timestamps

### 1.1 Phase 3 task classification

The initial Phase 3 classification is a separate immutable value object:

```yaml
stack: mixed
intent: modify
artifact_target: component
feature_module: customer
risk: medium
reasons:
  - dimension: stack
    code: stack_keyword_match
    matched_terms:
      - server-side
    detail: matched explicit stack terms
```

Values are:

- stack: `angular`, `spring`, `postgresql`, `mixed`, `unknown`
- intent: `create`, `modify`, `debug`, `refactor`, `review`, `explain`, `unknown`
- artifact target: `component`, `service`, `controller`, `repository`,
  `migration`, `unknown`
- feature module: a normalized known module identifier or `null`
- risk: `low`, `medium`, `high`

Every dimension has at least one reason. Reason codes are a closed, stable enum,
and reasons use canonical dimension, code, matched-term, and detail ordering.
The value object is an input to later retrieval work; it does not select
candidates, build context, create a task session, or invoke an LLM.

### 1.2 Phase 3 lexical retrieval candidate

The initial lexical candidate contract represents an indexed repository
artifact independently from persistence adapters:

```yaml
identity:
  source: repository_artifact
  value: artifact_123
provenance:
  path: src/app/customer/customer-table.component.ts
  artifact_type: angular_component
  language: typescript
  symbols:
    - CustomerTableComponent
reasons:
  - code: task_text_token_match
    matches:
      - term: customer
        fields:
          - path
          - symbol
      - term: table
        fields:
          - path
          - symbol
    detail: normalized task tokens matched indexed artifact metadata
```

Candidate reason codes are closed values for task text, classified feature
module, classified artifact target, and classified stack token matches. Candidate
and reason ordering is canonical. Generation outcomes distinguish matches, an
empty artifact index, and a non-empty index with no lexical match.

This contract contains evidence for later retrieval stages. It is not a
retrieval decision and contains no score, rank, filter result, eligibility
decision, or selection state.

### 1.3 Phase 3 repository-candidate hard-filter decision

The initial hard-filter contract associates each lexical candidate with an
explicit pre-scoring disposition while retaining its identity, provenance, and
lexical evidence:

```yaml
candidate:
  identity:
    source: repository_artifact
    value: artifact_mock
  provenance:
    path: src/app/customer/mocks/customer.mock.ts
    artifact_type: typescript_source
    language: typescript
    symbols: []
  reasons:
    - code: task_text_token_match
      matches:
        - term: customer
          fields:
            - path
      detail: normalized task tokens matched indexed artifact metadata
disposition: excluded
reasons:
  - code: quality_not_allowed
    values:
      - forbidden
    detail: artifact quality is not allowed by the pre-scoring safety policy
  - code: role_not_allowed
    values:
      - mock
    detail: artifact role is not allowed by the current task-sensitive filter policy
```

Filter reason codes are closed values for production-role acceptance, targeted
migration acceptance, disallowed roles, disallowed quality, and retained
classification safety evidence. Decisions and reasons use canonical ordering,
and source outcomes remain visible when candidate generation produced an empty
index or no lexical match.

The contract is not a score, rank, truncation, diversity, selection,
production-pattern eligibility, or context decision. Excluded candidates remain
first-class results so a strong lexical match cannot hide unsafe provenance.

### 1.4 Phase 3 repository-candidate lexical score decision

The initial lexical score contract wraps every hard-filter decision without
discarding its candidate, provenance, lexical evidence, disposition, or filter
reasons:

```yaml
filter_decision:
  candidate:
    identity:
      source: repository_artifact
      value: artifact_123
    provenance:
      path: src/app/customer/customer-table.component.ts
      artifact_type: angular_component
      language: typescript
      symbols:
        - CustomerTableComponent
    reasons:
      - code: artifact_target_token_match
        matches:
          - term: component
            fields:
              - path
              - artifact_type
              - symbol
        detail: classified artifact-target tokens matched indexed artifact metadata
  disposition: included
  reasons:
    - code: production_role_allowed
      values:
        - production
      detail: production role satisfies the repository-artifact hard filter
disposition: scored
reason: included_candidate_scored
score:
  total: 6
  components:
    - code: artifact_target_match
      source_reason: artifact_target_token_match
      matches:
        - term: component
          fields:
            - path
            - artifact_type
            - symbol
      unit_weight: 2
      evidence_count: 3
      points: 6
```

Score dispositions and reason codes are closed values. Components use closed
codes for task-text, feature-module, artifact-target, and stack evidence. One
evidence occurrence is one matched normalized term in one indexed metadata
field. Fixed integer unit weights are `4`, `3`, `2`, and `1` respectively.
Component points equal unit weight times evidence occurrences, and the total
equals the component sum.

Only included hard-filter decisions receive scores. Excluded candidates have
the `unscored` disposition, the `hard_filter_excluded` reason, and no score, so
no lexical value can restore them. Decisions remain in canonical candidate
identity order rather than score order. Empty-index and no-match source outcomes
remain explicit.

This contract does not add semantic, graph, quality, intent, or recency
components. It does not rank, truncate, diversify, select, rerank, persist a
retrieval trace, build context, or register `smc context`.

### 1.5 Phase 3 repository-candidate lexical rank decision

The lexical rank contract wraps every score decision and keeps rank separate
from the lexical score. Its abbreviated shape is:

```yaml
score_decision:
  filter_decision:
    candidate: complete lexical candidate
    disposition: included
    reasons: complete filter reasons
  disposition: scored
  reason: included_candidate_scored
  score:
    total: 30
    components: complete lexical score components
disposition: ranked
reason: scored_candidate_ranked
rank: 1
tie_breaker: canonical_candidate_key
```

Only scored, included candidates receive ranks. They are ordered by descending
lexical total and then by the canonical candidate key `(source, identity value,
provenance path)`. Ranks are unique and contiguous from one. The tie-breaker
code is closed and recorded on every ranked decision, including candidates
whose totals do not happen to tie.

Excluded candidates retain their complete score, filter, candidate, provenance,
and lexical-evidence chain. They have the `unranked` disposition, the
`hard_filter_excluded` reason, and no rank or tie-breaker. Ranked decisions
precede excluded decisions; excluded decisions retain canonical candidate
ordering. Empty-index and no-match source outcomes remain explicit.

This contract does not truncate, diversify, select, rerank, persist retrieval
traces, build context, or register `smc context`. It adds no semantic, graph,
quality, intent, recency, Git-history, embedding, or LLM signal.

### 1.6 Phase 3 repository-candidate retrieval trace

The initial retrieval trace is an immutable in-memory explanation over completed
decisions. It preserves the complete task classification, lexical candidate
generation, hard-filter result, lexical-score result, and lexical-rank result as
separate fields. The nested candidate identity, provenance, exact lexical
evidence, filter reasons, score components, and rank decisions are therefore
retained without flattening or recomputation.

The trace has a closed overall outcome of `matches`, `empty_index`, or
`no_match`. Its five stage decisions use closed stage, outcome, and reason codes
in this canonical order:

1. task classification
2. lexical candidate generation
3. repository-candidate hard filtering
4. repository-candidate lexical scoring
5. repository-candidate lexical ranking

Classification uses the `completed` stage outcome. Every later stage explicitly
repeats the source outcome. Validation requires every generated candidate to be
preserved by filtering, every filter decision by scoring, and every score
decision by ranking; it also rejects missing, reordered, or disconnected
stages.

Trace construction is read-only and in-memory. It does not persist, truncate,
diversify, select, rerank, build context, mutate source, or register
`smc context`, and it introduces no additional retrieval signal.

### 1.7 Phase 3 repository-candidate retrieval-explanation output

The output contract is an immutable canonical projection over one complete
`RepositoryCandidateRetrievalTrace`. It retains that trace as a first-class
field and separately exposes:

1. the unchanged overall trace outcome
2. the unchanged five canonical stage explanations
3. included candidates in their existing contiguous lexical-rank order
4. excluded candidates in their existing canonical unranked order

Every candidate output contains the complete lexical-rank decision, and
therefore the nested score decision, filter decision, candidate identity,
provenance, and exact lexical evidence. Ranked inclusions use the closed
`ranked_included_candidate` output and `lexical_rank_preserved` reason.
Exclusions use the closed `excluded_candidate` output and
`hard_filter_exclusion_preserved` reason.

Validation rejects an altered outcome, missing or reordered stage explanation,
missing or reordered candidate, changed decision, and output or reason that
disagrees with its rank disposition. Empty-index and no-match traces produce
explicit outcomes and empty candidate views.

Output construction is read-only and in-memory. It does not rescore, rerank,
restore exclusions, truncate, diversify, select, build context, persist,
mutate source, or register `smc context`, and it adds no retrieval signal.

### 1.8 Phase 3 repository-candidate retrieval-failure output

Retrieval failures use a separate immutable output contract with the sole
outcome `failed`; valid `empty_index` and `no_match` explanation outcomes are
not failures. The initial closed failure taxonomy covers only deterministic
boundaries already present in the lexical flow:

1. invalid task text
2. duplicate indexed repository-artifact identities
3. a candidate identity missing from the supplied index
4. candidate provenance that disagrees with its indexed artifact

Each reason deterministically fixes its broader failure code, failed pipeline
stage, and canonical explanation. Optional diagnostics preserve only an
existing repository-candidate identity and one or more normalized
project-relative paths in canonical order. The contract accepts no exception
message, traceback, absolute path, secret, or environment-derived detail.

Failure construction is read-only and in-memory. It does not catch or retain
exceptions, access persistence or the filesystem, reconsider retrieval
decisions, construct context, mutate source, or register `smc context`.

### 1.9 Phase 3 repository-candidate retrieval-flow result

The in-memory retrieval-flow result is the explicit union of the existing
`RepositoryCandidateRetrievalExplanation` success contract and
`RepositoryCandidateRetrievalFailure` failure contract. No wrapper flattens or
duplicates either model. Successful results retain `matches`, `empty_index`, or
`no_match`; only the closed known invalid-input and candidate-reconciliation
reasons produce `failed`.

The coordinator accepts task text, a validated indexed-artifact tuple, and the
optional validated feature-module catalog. It composes the completed
classification, generation, filtering, scoring, ranking, trace, and explanation
services. Duplicate identity evidence is selected by canonical identity and
path order. Candidate reconciliation exposes only the candidate identity and
the normalized project-relative candidate and artifact paths already present
in memory.

This result adds no retrieval signal and performs no filesystem access,
persistence, truncation, diversity, selection, reranking, context construction,
source mutation, or CLI registration.

### 1.10 Phase 3 repository-candidate selection result

The ranked-candidate selection contract is an immutable bounded view over one
successful `RepositoryCandidateRetrievalExplanation`. It accepts a strict
positive integer maximum included-candidate count and exposes:

1. the complete unchanged source explanation
2. the unchanged successful outcome
3. at most that many ranked inclusions, as the exact lexical-rank prefix
4. every existing hard-filter exclusion unchanged and in its existing order

Selected outputs retain their complete lexical-rank decisions, including their
original contiguous ranks, scores, filter decisions, candidate provenance, and
lexical evidence. Selection never renumbers, reorders, or recomputes a decision.
A limit larger than the ranked set retains the complete set. `empty_index` and
`no_match` explanations produce successful empty selections.

The adjacent application result is the explicit union of this success contract
and the existing retrieval-failure contract. Existing failures pass through
unchanged and are not reclassified as selection failures.

Selection is read-only and in-memory. It does not construct context, read file
contents, persist output, register a CLI command, diversify, rerank, mutate
source, or add semantic similarity, graph proximity, recency, Git history,
quality boosts, embeddings, or an LLM.

### 1.11 Phase 3 repository context-input plan

The repository context-input planning contract is an immutable metadata-only
projection over one successful `RepositoryCandidateSelection`. It exposes:

1. the complete unchanged source selection
2. the unchanged successful outcome
3. one planned input for each selected candidate, in exact lexical-rank order
4. every existing hard-filter exclusion unchanged and in its existing order

Each planned input contains only the existing repository-candidate identity,
complete indexed provenance, original lexical rank, and existing inclusion
reason. Provenance includes the normalized repository-relative path, artifact
type, optional language, and complete canonical symbol tuple. The plan neither
reconstructs nor changes those values.

`empty_index` and `no_match` selections produce successful empty plans. The
adjacent application result remains an explicit union with the existing
retrieval-failure contract, and existing failures pass through as the same
object without reclassification.

Planning is read-only and in-memory. It does not read file contents, estimate
or allocate tokens, render context, persist output, register a CLI command,
diversify, rerank, mutate source, or introduce semantic similarity, graph
proximity, recency, Git history, quality boosts, embeddings, or an LLM.

### 1.12 Phase 3 loaded repository context inputs

The content-loading contract is an immutable projection over one successful
`RepositoryContextInputPlan`. It contains the complete unchanged source plan,
its unchanged outcome, loaded inputs in exact planned order, and every existing
hard-filter exclusion unchanged.

Each loaded input retains its complete planned input plus the same candidate
identity, indexed provenance, original lexical rank, and inclusion reason. Its
only new value is the exact UTF-8 text read for the planned
repository-relative path. Validation rejects reordered inputs, disconnected
planned evidence, changed metadata, changed exclusions, and unplanned fields.

The adjacent failure contract identifies the exact planned input and one closed
failure code: `repository_escape`, `inconsistent_path_evidence`,
`missing_input`, `non_file_input`, `unreadable_input`, `invalid_utf8`, or
`changed_input`. It exposes no absolute path or host exception text. Loading
stops at the first failure and never returns a partial successful result.
`empty_index` and `no_match` plans remain successful empty loaded results, and
an existing retrieval failure passes through as the same object.

Loading is read-only and does not estimate or allocate tokens, choose excerpts
or representations, render context, persist output, register a CLI command,
diversify, rerank, mutate source, or introduce semantic similarity, graph
proximity, recency, Git history, quality boosts, embeddings, or an LLM.

### 1.13 Phase 3 estimated repository context inputs

The token-estimation contract is an immutable projection over one successful
`LoadedRepositoryContextInputs` result. It retains that complete loaded result,
the unchanged successful outcome, estimated inputs in exact loaded-input order,
and every existing hard-filter exclusion unchanged.

Each estimated input retains its complete loaded input and repeats its unchanged
candidate identity, indexed provenance, original lexical rank, inclusion
reason, and exact content. It adds only a contiguous one-based input order, the
versioned estimator identity, and a strict non-negative integer estimate. The
initial adapter contract is `utf8_bytes_ceiling_divided_by_four` version `1`:
the estimate is the UTF-8 byte length divided by four and rounded up, with empty
content estimated as zero.

The application validates adapter-returned estimator identity, candidate
identity, repository-relative path, input order, exact content, and estimate.
Missing, negative, non-integer, reordered, or disconnected evidence becomes a
closed failure for the first affected loaded input; no partial successful result
is returned. `empty_index` and `no_match` remain successful empty estimated
results without estimator calls. Existing retrieval and content-loading
failures pass through as the same objects without reclassification.

Estimation is deterministic, read-only, and in-memory. It does not allocate
section budgets, truncate content, choose excerpts or representations, render
context, persist output, register a CLI command, diversify, rerank, mutate
source, or introduce semantic similarity, graph proximity, recency, Git
history, quality boosts, embeddings, a reranker, or an LLM.

### 1.14 Phase 3 repository context-input token accounting

The token-accounting contract is an immutable projection over one successful
`EstimatedRepositoryContextInputs` result and one explicit strict positive
maximum-context-token value. It preserves that complete estimated result, its
estimator identity and successful outcome, every estimated input in exact
input order, and every hard-filter exclusion unchanged.

The total is only the exact sum of the existing strict non-negative per-input
estimates. A closed `within_budget` or `exceeds_budget` outcome exposes,
respectively, the exact non-negative remaining tokens or exact positive excess
tokens. Equality is within budget. Validation rejects an inconsistent total,
maximum, fit outcome, remaining or excess evidence, estimator identity, source
outcome, input ordering or evidence, exclusions, and unplanned fields.

`empty_index` and `no_match` remain successful zero-total, within-budget
results whose remaining tokens equal the complete maximum. Existing retrieval,
content-loading, and token-estimation failures pass through as the same objects
without reclassification or reconstruction.

Accounting is deterministic, read-only, and in-memory. It does not allocate
section budgets, truncate content, omit inputs, select excerpts or
representations, render context, persist output, register a CLI command,
diversify, rerank, mutate source, or introduce semantic similarity, graph
proximity, recency, Git history, quality boosts, embeddings, a reranker, or an
LLM.

### 1.15 Phase 3 repository context-input budget selection

The whole-input budget-selection contract is an immutable projection over one
successful `RepositoryContextInputTokenAccounting` result. It preserves that
complete accounting result and repeats its estimator identity, source outcome,
strict positive maximum, exact total, budget-fit evidence, every estimated
input, and every hard-filter exclusion unchanged.

When the accounted total fits, every input is admitted unchanged. When it
exceeds the maximum, the admitted inputs are exactly the longest
lexical-order prefix whose existing estimates fit. Selection stops at the
first input that would exceed the maximum, even if a later input has a smaller
or zero estimate. If the first input does not fit, the admitted prefix is
empty. Inputs are never split, truncated, rewritten, or reordered.

Every non-admitted input is preserved as immutable budget-exclusion evidence
that retains the complete estimated input and repeats its identity, provenance,
rank, inclusion reason, content, one-based order, and estimate unchanged. The
selection exposes exact admitted and excluded estimate sums plus the
non-negative difference between the maximum and admitted sum. Validation
reconstructs the required prefix and suffix, checks their continuity and source
connections, and closes over all totals and repeated accounting evidence.

`empty_index` and `no_match` remain successful empty selections with the
complete maximum remaining. Existing retrieval, content-loading, and
token-estimation failures pass through as the same objects. Selection is
deterministic, read-only, and in-memory. It does not allocate section budgets,
choose excerpts or representations, render or persist context, register a CLI
command, diversify, rerank, mutate source, or introduce semantic similarity,
graph proximity, recency, Git history, quality boosts, embeddings, a reranker,
or an LLM.

### 1.16 Phase 4 context section-budget allocation

The initial section-budget contract is an immutable, versioned capacity
allocation independent of repository retrieval and whole-input selection.
`maximum_tokens` means the complete model window. A strict non-negative integer
`model_output_reserve_tokens` smaller than that window is subtracted to derive
the strict positive `maximum_context_tokens`. This derived value is the total
capacity shared by all context sections; it is not the repository-input
capacity.

The `percentage_largest_remainder` version 1 policy defines seven canonical
section identities in order:

1. `task`
2. `mandatory_rules`
3. `architecture`
4. `patterns`
5. `repository_evidence`
6. `warnings`
7. `output_contract`

Their weights are 3, 15, 10, 25, 37, 5, and 5 percent. Task classification is
accounted within `task`, while excluded or dangerous examples are accounted
within `warnings`. Each allocation records the exact percentage floor and
whether the section received one remainder token. Remainders go to descending
fractional parts, with canonical identity order resolving ties. The allocation
sum must equal the derived context maximum, and allocation plus output reserve
must equal the complete maximum.

All models are frozen and forbid unknown fields. Inputs require strict integers.
Closed validation rejects unsupported policy identities, noncanonical or
duplicate sections, changed weights, inconsistent floors or remainder
assignment, and disagreement among the derived maximum and section, context,
reserve, or full-window totals.

This contract does not select content, excerpts, or representations; split or
truncate content; load knowledge or patterns; render or persist context; invoke
a model; mutate source; or register a CLI command.

### 1.17 Phase 4 repository-evidence section-budget handoff

The immutable handoff joins one complete
`ContextSectionBudgetAllocation` to the existing repository context-input
accounting and whole-input selection contracts. It extracts exactly the
canonical `repository_evidence` entry and uses its `allocated_tokens` as the
strict repository-evidence capacity. It does not pass the larger total context
maximum to repository selection.

The result preserves the complete source allocation, the exact canonical
section-budget object, and the complete existing repository context-input
result. It repeats three deliberately distinct values:

- `maximum_tokens`: the complete model window
- `maximum_context_tokens`: the derived capacity for all context sections
- `repository_evidence_capacity_tokens`: only the canonical repository section

For successful selections, the existing nested repository-input
`maximum_context_tokens` field equals
`repository_evidence_capacity_tokens`. That older nested field is the generic
maximum consumed by the Phase 3 selector; the handoff's explicit field removes
any ambiguity about which Phase 4 capacity was supplied. Existing retrieval,
loading, and estimation failures remain the same objects inside the handoff
result.

The handoff delegates unchanged to exact token accounting and longest
whole-input lexical-prefix selection. It does not change ranking or prefix
policy, split or truncate content, choose excerpts or representations, load
knowledge or patterns, render or persist context, register commands, or invoke
an LLM.

### 1.18 Phase 4 repository-evidence representation planning

The first representation planner is the immutable
`admitted_full_file` version 1 contract. It accepts one complete
`RepositoryEvidenceSectionBudgetHandoff`. Successful whole-input selections
produce exactly one `full_file` representation for each already-admitted input
in lexical order. Each representation retains the source admitted input and
repeats its identity, provenance, rank, inclusion reason, complete content,
input order, and token estimate unchanged. A separate contiguous
`representation_order` records planning order.

The plan retains the complete handoff and repeats the full model window, total
context maximum, and repository-evidence capacity under their distinct
meanings. `planned_representation_tokens` is the exact sum of the unchanged
admitted estimates.
`remaining_repository_evidence_tokens` is repository-evidence capacity minus
that planned sum; both values must also agree with the source whole-input
selection accounting. Existing retrieval, loading, and estimation failures
pass through as the same objects instead of becoming plans.

Planning does not reconsider the excluded suffix, rerank inputs, estimate
tokens again, read or rewrite files, split or truncate content, select excerpts,
render representations, load knowledge or patterns, persist output, mutate
source, register commands, or invoke a model.

### 1.19 Phase 4 repository-evidence file excerpting

The initial file-excerpting contract is the immutable
`admitted_full_file_lines` version 1 policy over a complete successful
`RepositoryEvidenceRepresentationPlan`. It creates exactly one
`full_file_line_range` excerpt for every planned representation in unchanged
lexical and representation order. The excerpt preserves its complete source
representation, candidate identity, provenance, rank, inclusion reason,
content, input and representation orders, estimator identity, and estimate.
Existing upstream failures pass through as the same objects.

Line accounting uses one-based, inclusive boundaries over LF-delimited
physical lines. Non-empty full-file content starts at line 1 and ends at its
exact source line count; a final LF terminates the preceding line and does not
create a synthetic empty line. Empty content records zero source and excerpt
lines with absent start and end boundaries. The complete line range is closed
evidence: missing, partial, non-one-based, or inconsistent boundaries are
rejected.

The excerpt plan preserves the full model window, derived total context
maximum, repository-evidence capacity, and planned representation total as
distinct values. `excerpt_tokens` is the exact sum of the unchanged excerpt
estimates. `remaining_repository_evidence_tokens` is repository capacity minus
that excerpt total and must equal the source representation plan's remaining
capacity. A complete one-to-one excerpt mapping is required, so incomplete,
reordered, rewritten, or inconsistently accounted evidence is rejected.

This contract does not reconsider the excluded suffix, change ranking or
whole-input prefix selection, select partial ranges, re-estimate tokens, load
or rewrite files, render or persist output, mutate source, load knowledge or
patterns, register commands, or use semantic, graph, recency, history, quality,
embedding, reranking, or model-based policy.

### 1.20 Phase 4 repository-evidence section serialization

The initial repository-evidence serializer is
`canonical_repository_evidence_section` version 1. It consumes only a complete
successful `RepositoryEvidenceExcerptPlan` and creates one immutable
`repository_evidence` section. Every source excerpt maps one-to-one to a
canonical section item containing its exact candidate identity, project-relative
path, inclusion reason, inclusive line range, unchanged content, lexical rank,
input, representation, excerpt, and section orders, estimator identity, and
token estimate. Existing upstream failures pass through as the same objects.

The serialized section preserves the complete excerpt plan, including the
representation plan, section-budget handoff, allocation, source retrieval and
input decisions, exclusions, contents, accounting, and failure evidence.
`serialized_tokens` is the exact sum of section-item estimates and must equal
`excerpt_tokens`; remaining capacity must equal both section capacity minus that
sum and the source excerpt plan's remaining capacity. Missing, reordered,
rewritten, unknown, or inconsistently accounted serialization evidence is
rejected by closed immutable validation.

This is only the canonical repository-evidence section representation. It does
not build or render a complete multi-section context packet, reconsider inputs
or excerpts, load other sections, persist output, mutate source, register a CLI
command, or introduce semantic, graph, recency, history, quality, embedding,
reranking, or model-based policy.

### 1.21 Phase 4 repository warnings-section planning

The initial warnings planner is `hard_filter_repository_warnings` version 1.
It consumes the complete successful serialized repository-evidence section and
projects each already-preserved hard-filter exclusion into one immutable
`warnings` item. Each item retains its exact source exclusion, candidate
identity, project-relative provenance and path, closed filter reasons, and
one-based existing evidence order. The warning order must equal that preserved
exclusion order.

The plan keeps the complete serialized section as its source, so all excerpt,
representation, section-budget, allocation, retrieval, context-input, ranking,
prefix, content, line, estimator, estimate, total, remaining-capacity, and
failure evidence remains unchanged. Whole-input budget suffix exclusions are
not hard-filter decisions and cannot appear as dangerous-example warnings.
Missing, reordered, rewritten, invented, unknown, or inconsistent warning
evidence is rejected; existing upstream failures pass through unchanged.

This contract does not classify new evidence, reconsider retrieval, rerank,
diversify, read files, load knowledge or patterns, budget or render the warnings
section, build another section or a complete packet, persist output, mutate
source, register a CLI command, or invoke semantic, graph, history, embedding,
reranking, or model-based policy.

### 1.22 Phase 4 repository warnings-section serialization

The initial structured warnings serializer is
`canonical_repository_warnings_section` version 1. It consumes the complete
successful warnings plan and projects each planned warning one-to-one, in
existing warning order, into one immutable section item. Each item keeps its
exact source warning, candidate identity, project-relative provenance and path,
closed exclusion reasons, evidence order, warning order, and matching one-based
section order.

The serialized section keeps the complete warnings plan as its source. This
preserves the nested serialized repository-evidence section and every excerpt,
representation, section-budget allocation, retrieval and context-input
decision, lexical and pipeline order, ranking and prefix decision, hard-filter
exclusion, budget-only suffix exclusion, content, line range, estimator,
estimate, total, remaining capacity, and failure object unchanged. Budget-only
suffix exclusions remain distinct and cannot become warning items. Closed
validation rejects missing, reordered, rewritten, invented, unknown, or
inconsistent evidence; existing upstream failures pass through by identity.

This contract does not create human warning prose, estimate warning tokens,
budget or select warnings, reconsider retrieval, classify or rerank inputs,
read files, load knowledge or patterns, build unrelated sections or a complete
packet, render, persist, mutate source, register a CLI command, or introduce
semantic, graph, recency, Git-history, quality-boost, embedding, reranking, or
model-based policy.

### 1.23 Phase 4 context-only output-contract section planning

The initial output-contract planner is `context_only_output_contract` version
1. It consumes only the complete successful
`SerializedRepositoryWarningsSection` and creates one immutable
`output_contract` section plan. Required response elements and prohibitions are
different directive types with separate one-based order. Their closed
identities exactly encode the documented context-only requirements: concise
task interpretation, files that should change, implementation plan, and risks
and unknowns are required; writing code and calling tools not listed by the
runtime are prohibited.

The plan keeps the complete serialized warnings section as its source. Its
warnings plan, serialized repository-evidence source, every nested excerpt and
representation, section-budget allocation, retrieval and context-input
decision, lexical and pipeline order, ranking and prefix decision, hard-filter
exclusion, budget-only suffix exclusion, content, line range, estimator
identity, estimate, total, remaining capacity, and failure object remain
unchanged. Missing, reordered, rewritten, invented, unknown, duplicated, or
inconsistent directives are rejected; existing upstream failures pass through
by identity.

This contract does not render Markdown, estimate output-contract tokens,
allocate or select within its budget, reconsider retrieval, classify or rerank
inputs, read files, load knowledge or patterns, build unrelated sections or a
complete packet, persist output, mutate source, register a CLI command, or use
semantic, graph, recency, Git-history, quality-boost, embedding, reranking, or
model-based policy.

### 1.24 Phase 4 context-only output-contract section serialization

The initial serializer is `canonical_output_contract_section` version 1. It
consumes only a complete successful `OutputContractSectionPlan` and maps every
required response element and prohibition one-to-one into separate closed,
immutable serialized directive types. Each serialized item preserves the exact
source directive, identity, canonical directive order, and one-based section
order. The two directive categories remain structurally distinct.

The serialized section keeps the complete output-contract plan as its source.
This transitively preserves the serialized warnings section, warnings plan,
serialized repository-evidence source, every nested excerpt, representation,
section-budget allocation, retrieval and context-input decision, lexical and
pipeline order, ranking and prefix decision, hard-filter exclusion, budget-only
suffix exclusion, content, line range, estimator identity, estimate, total,
remaining capacity, and failure object unchanged. Missing, reordered,
rewritten, invented, unknown, duplicated, or inconsistent serialized
directives are rejected; existing failures pass through by identity.

This contract does not render human Markdown, estimate output-contract tokens,
allocate or select within its budget, reconsider retrieval, classify or rerank
inputs, load files, knowledge, or patterns, build unrelated context sections,
render or persist a complete packet, register CLI commands, mutate source, or
introduce semantic, graph, recency, Git-history, quality-boost, embedding,
reranking, or model-based policy.

### 1.25 Phase 4 canonical context serialization

The initial context serializer is `canonical_context` version 1. It consumes
only a complete successful `SerializedOutputContractSection` and places that
exact immutable object in one closed, immutable `SerializedContext` boundary.
The complete output-contract serialization and every nested directive,
warnings and repository-evidence object, excerpt, representation,
section-budget allocation, retrieval and context-input decision, ordering,
exclusion, content value, line range, estimator, estimate, total, remaining
capacity, and failure object remain unchanged. Existing upstream failures pass
through by identity.

This smallest canonical boundary does not invent a human Markdown format,
construct missing task, mandatory-rules, architecture, or pattern sections,
estimate or allocate tokens, select or reconsider content, load files,
knowledge, or patterns, render or persist a packet, mutate source, register a
CLI command, or introduce semantic, graph, recency, Git-history,
quality-boost, embedding, reranking, or model-based policy.

### 1.26 Phase 4 context task-section planning and serialization

The `context_task_section` version 1 planner consumes explicit validated task
text and one complete successful `SerializedContext`. It extracts the exact
existing `TaskClassification` from the nested retrieval trace and places the
text, classification, source context, canonical `task` identity, and planner
identity in one closed immutable `ContextTaskSectionPlan`. It neither
reclassifies the task nor rewrites or duplicates classification evidence.
Existing retrieval, loading, and estimation failures pass through by identity.

The `canonical_context_task_section` version 1 serializer places that exact
text and classification in a closed immutable `SerializedContextTaskSection`
while retaining the complete plan and source context unchanged. Validation
rejects unsupported identities, another section identity, blank or
whitespace-padded task text, altered classification evidence, rewritten plan
values, unknown fields, and mutation.

These contracts are separate from the existing `SerializedContext`,
`ContextExplanation`, and `StoredContextPacket` payloads. They add no task
interpretation, token estimation, budget selection, Markdown or JSON
rendering, mandatory rules, architecture, patterns, source loading,
persistence, model invocation, or CLI behavior.

### 1.27 Phase 4 mandatory-rules section planning and serialization

The `classified_task_mandatory_rules` version 1 planner consumes one complete
successful `SerializedContextTaskSection` and the complete already-validated
knowledge inventory. Its closed immutable `MandatoryRulesSectionPlan`
preserves both sources, uses the canonical `mandatory_rules` identity, and
contains the exact selected `KnowledgeItem` objects without rewriting content,
scope, provenance, status, dates, or metadata. Existing retrieval, loading,
and estimation failures pass through by identity.

Selection includes only `active` items with `mandatory` priority. Every
populated scope dimension is conjunctive. A resolved stack or module must match
exactly; a resolved artifact target matches either its exact symbolic value or
a stack-qualified artifact type ending in that target, such as
`angular_component`. `mixed` or `unknown` stack, an absent feature module, and
an `unknown` artifact target are treated conservatively as unresolved and do
not exclude a mandatory item on that dimension. Selected items use the
existing `(precedence, id, source)` ordering. The complete input inventory,
including deprecated, recommended, informational, and out-of-scope items,
remains unchanged as audit evidence.

Version 1 intentionally performs no validity-date evaluation because it has no
explicit as-of input.

The adjacent `canonical_mandatory_rules_section` version 1 serializer maps
every selected `KnowledgeItem` one-to-one and in plan order into a
`SerializedMandatoryRuleItem`. Each item retains its exact source object,
identifier, kind, priority, status, origin, scope, tags, validity dates,
content, provenance, and one-based section order. The closed immutable
`SerializedMandatoryRulesSection` retains the complete plan, inventory, and
serialized task-section chain and rejects unsupported identities, another
section identity, missing, reordered, rewritten, invented, or unknown values,
and mutation. Existing failures pass through by identity.

These contracts add no semantic conflict resolution, content rewriting, token
estimation, budget selection, packet assembly, source loading, persistence,
Markdown or JSON rendering, model invocation, or CLI behavior.

### 1.28 Phase 4 architecture-constraints section planning

The `classified_task_architecture_constraints` version 1 planner consumes one
complete successful `SerializedMandatoryRulesSection`. Its closed immutable
`ArchitectureConstraintsSectionPlan` preserves that exact source chain, uses
the canonical `architecture` identity, and contains only exact `KnowledgeItem`
objects from the preserved inventory.

Selection requires `active` status and `architecture_decision` kind, applies
the same conservative conjunctive task-scope matching as mandatory rules, and
uses the existing `(precedence, id, source)` ordering. Decisions already
selected by the mandatory-rules plan are not selected again. Their exact IDs,
in mandatory-rule order, are exposed by `excluded_as_mandatory_rule_ids`; this
is the only deduplication rule. There is no fallback to constraints, rules,
guidelines, inactive items, or unscoped external content. Existing upstream
failures pass through by identity.

This contract adds no validity-date evaluation, semantic conflict resolution,
token estimation or selection, structured architecture serialization, packet
assembly, source loading, persistence, rendering, model invocation, or CLI
behavior.

### 1.29 Phase 4 approved-pattern section planning

The `explicit_intent_stack_approved_patterns` version 1 planner consumes one
complete successful `SerializedArchitectureConstraintsSection`, the complete
validated `Pattern` inventory, explicit symbolic task intents, and explicit
detected project-stack versions. `ApprovedPatternsSectionPlan` preserves those
sources unchanged under the canonical `patterns` identity.

Selection requires exact `approved` status, at least one exact task-intent
overlap, and compatibility with every pattern stack requirement. Project
versions are numeric dotted values. Pattern constraints support `>=`, `>`,
`<=`, `<`, and `==`; comma-separated clauses are conjunctive. Missing stacks,
incompatible versions, unsupported constraints, intent mismatch, and
non-approved status are closed exclusion reasons. Every inventory pattern has
one decision ordered by `(id, metadata_path)` with its exact source object,
matched intents, and per-stack evidence. Selected patterns retain that order.
Existing failures pass through by identity.

The adjacent `canonical_approved_patterns_section` version 1 serializer
projects selected patterns one-to-one and in plan order, preserving the exact
source pattern and decision and exposing all existing `Pattern` fields
unchanged plus one-based section order. Exact `approved` status is the only
available approval evidence; no human rationale or source-file content is
invented. The complete plan and source chain remain unchanged, and existing
failures pass through by identity. These contracts add no validity-date
evaluation, source loading, token behavior, assembly, rendering, persistence,
model invocation, or CLI behavior.

### 1.30 Phase 4 canonical context-section aggregation

The initial context-section aggregator is `canonical_context_sections` version
1. It consumes one complete successful `SerializedApprovedPatternsSection`,
which already reaches all seven serialized sections through its nested source
chain. Its closed immutable `AggregatedContextSections` preserves that exact
terminal source and exposes the exact existing section objects in canonical
`ContextSectionIdentity` order: `task`, `mandatory_rules`, `architecture`,
`patterns`, `repository_evidence`, `warnings`, and `output_contract`.

The aggregation identity is explicit and versioned. Validation rejects unknown
fields, unsupported identity versions, missing or reordered section identities,
and sections that do not belong to the one preserved source chain. The
application aggregator reconstructs and reserializes nothing, and existing
upstream failures pass through by identity.

This boundary is not a rendered or persisted context packet. It adds no token
estimation, allocation, or selection; validity-date behavior; pattern source
loading; approval rationale; rendering; persistence; model invocation; or CLI
behavior.

ADR-0005 accepts `AggregatedContextSections` as the direct structured source for
any future renderer. No additional assembly model is introduced because the
aggregate already owns canonical order and shared source continuity. The older
`SerializedContext` → `ContextExplanation` → `StoredContextPacket` version 1
lineage remains separate, unchanged, and pre-aggregation; none of those models
is redefined as a rendered or complete seven-section packet. The rendered
representation, its full-packet accounting, and any future persistence contract
remain unresolved.

ADR-0006 accepts only the ordering between the next contracts. An exact future
renderer must exist before full-packet accounting, and accounting must consume
one complete rendered representation while retaining its exact aggregate
source. Existing section allocations and repository-input estimates preserve
their narrower meanings and are not evidence of complete-packet or
cross-format budget fit. No renderer model, accounting model, token behavior,
or downstream contract is defined yet.

ADR-0007 narrows the next specification target to human-readable Markdown. It
does not define a renderer model or promote the conceptual packet outline into
an exact representation. Renderer identity, version, output type, encoding,
headings, item projection, escaping, whitespace, separators, and empty-section
behavior remain unresolved. JSON remains a separate future representation with
separate accounting evidence, and every existing source-continuity and
stored-packet constraint remains unchanged.

### 1.31 Phase 4 canonical context explanation

The initial context explainer is `canonical_context_explanation` version 1. It
accepts only the completed `canonical_context` version 1 result and places that
exact immutable `SerializedContext` in one closed, immutable
`ContextExplanation` evidence boundary. The source context already retains the
documented included repository items, source provenance, lexical scores and
reasons, token estimates, hard-filter policy effects, and hard-filter and
budget exclusions through its complete nested model chain. The explainer
preserves that context and every output-contract, warning,
repository-evidence, excerpt, representation, section-budget, retrieval,
context-input, ordering, exclusion, content, line-range, estimator, estimate,
total, remaining-capacity, directive, and failure object unchanged. Existing
upstream failures pass through by identity.

This smallest explanation boundary adds no explanation prose or duplicate
evidence projection, does not reconsider retrieval, classification, ranking,
prefix selection, budgeting, token estimation, directive planning, or
serialization, and does not load files, knowledge, or patterns; render or
persist a packet; mutate source; register CLI behavior; or introduce semantic,
graph, recency, Git-history, quality-boost, embedding, reranking, or
model-based policy.

### 1.32 Phase 4 stored-context packet payload

The initial stored-context packet contract is
`canonical_stored_context_packet` version 1. It accepts only the completed
`canonical_context_explanation` version 1 result and places that exact immutable
`ContextExplanation` in one closed, immutable `StoredContextPacket` payload.
The complete explanation, serialized context, and every nested output-contract,
warning, repository-evidence, excerpt, representation, section-budget,
retrieval, context-input, ordering, exclusion, content, line-range, estimator,
estimate, total, remaining-capacity, directive, and failure object remain
unchanged. Existing upstream failures pass through by identity.

The accepted architecture states that context packets belong in SQLite. A
persisted packet is owned by one `TaskSession`, at most one exists per session,
and a later successful build replaces it. The owning `TaskSession.id` is both
the packet identity and the evidence supplied for lookup; the canonical packet
payload gains no identifier or owner field. The read-only application port
returns a packet or `None`, and the lookup module maps `None` to an immutable
`StoredContextPacketNotFound` result with the closed `not_found` outcome and
the supplied session id. An existing packet is returned unchanged.
Duplicate-payload behavior, timestamps, lifecycle, retention, cleanup, and the
storage schema remain unresolved. The write-only application persistence port
replaces the packet for a supplied `TaskSession.id`; its coordinator calls the
port only for a successfully built packet, returns that exact packet object,
and passes an upstream build failure through by identity without a write. A
narrow application use case composes the existing builder and coordinator from
the explanation result and supplied session id. No production storage mechanism
is defined. ADR-0004 records the accepted interfaces and remaining questions.
These application slices also add no rendering, source
loading, packet metadata, CLI behavior, or new
retrieval, classification, ranking, budgeting, estimation, directive,
serialization, or model policy.

## 2. RepositoryArtifact

Represents a file, symbol, migration, template, style, or configuration unit.

```yaml
id: artifact_123
path: src/app/customer/customer-table.component.ts
language: typescript
artifact_type: angular_component
role: production
quality: approved_candidate
module: customer
symbols:
  - CustomerTableComponent
flags:
  mock: false
  test: false
  storybook: false
  generated: false
  deprecated: false
```

### Artifact role

Allowed values:

- `production`
- `test`
- `mock`
- `demo`
- `storybook`
- `generated`
- `migration`
- `configuration`
- `documentation`
- `unknown`

### Artifact quality

Allowed values:

- `approved`
- `approved_candidate`
- `neutral`
- `discouraged`
- `forbidden`
- `unknown`

Role and quality are separate.

A test may be approved as a test pattern, but forbidden as a production implementation pattern.

## 3. KnowledgeItem

```yaml
id: knowledge_angular_facade
kind: rule
scope:
  stack: angular
  modules:
    - customer
priority: mandatory
content: Components must not call HTTP services directly.
source: knowledge/company/angular.md
status: active
valid_from: 2026-01-01
origin: company
```

Kinds:

- `rule`
- `guideline`
- `architecture_decision`
- `constraint`
- `warning`
- `documentation`

Priorities:

- `mandatory`
- `recommended`
- `informational`

Origins:

- `company`
- `project`
- `stack`

Origin is assigned by the knowledge source adapter from the configured
location. It is not authored in YAML front matter. The deterministic Phase 2
precedence classification is defined in
[`04-knowledge-and-patterns.md`](04-knowledge-and-patterns.md).

## 4. Pattern

```yaml
id: pattern_customer_filter
name: Customer table filtering
status: approved
quality: production
intents:
  - add_filtering
  - angular_table
stack:
  angular: ">=17"
  spring: ">=3.3"
source:
  repository: customer-portal
  commit: abc123
allowed_copy:
  - structure
  - naming
  - control_flow
prohibited_copy:
  - identifiers
  - business_constants
  - mock_data
constraints:
  - component_uses_facade
  - no_direct_http
```

Pattern status:

- `approved`
- `candidate`
- `deprecated`
- `forbidden`

The Pattern entity uses the `pattern.yaml` metadata contract defined in
[`04-knowledge-and-patterns.md`](04-knowledge-and-patterns.md). Intents and
constraints are symbolic identifiers, and `stack` maps stack identifiers to
non-empty compatibility constraints. Pattern provenance requires both a source
repository and source commit.

## 5. AntiPattern

Anti-patterns use a separate immutable domain model. They are not a
`KnowledgeKind` and do not alter the `KnowledgeItem` metadata contract.

```yaml
id: anti-inline-mock-data
kind: anti_pattern
severity: high
match:
  artifact_roles:
    - production
  indicators:
    - large_inline_object_array
message: Production components must not contain inline mock data.
action:
  retrieval: exclude_as_pattern
  review: fail
```

The Phase 2 model represents validated anti-pattern metadata only. Loading,
inventory, matching, retrieval filtering, and review enforcement are separate
application or policy concerns.

## 6. RetrievalDecision

```yaml
candidate_id: artifact_123
decision: included
score:
  semantic: 0.81
  lexical: 0.67
  graph: 0.92
  quality: 1.0
  recency: 0.8
final_score: 0.86
reasons:
  - same feature module
  - approved production artifact
  - depends on target facade
```

Decision:

- `included`
- `excluded`
- `truncated`

## 7. ContextPacket

```yaml
id: context_123
task_id: task_123
budget:
  maximum_tokens: 10000
  model_output_reserve_tokens: 3000
  maximum_context_tokens: 7000
  allocated_context_tokens: 7000
  total_accounted_tokens: 10000
sections:
  task: 210
  mandatory_rules: 1050
  architecture: 700
  patterns: 1750
  repository_evidence: 2590
  warnings: 350
  output_contract: 350
excluded_candidates:
  - artifact_customer_mock
```

Required sections:

1. task
2. task classification
3. mandatory rules
4. architecture summary
5. approved patterns
6. relevant repository evidence
7. explicit exclusions and warnings
8. output contract

## 8. TaskSession

Temporary task state.

```yaml
id: session_123
task_id: task_123
phase: analyze
selected_artifacts: []
selected_knowledge: []
tool_calls: []
decisions: []
expires_at: 2026-07-25T20:00:00Z
```

Session state must not automatically become permanent knowledge.

A persisted `StoredContextPacket` is owned and identified by `TaskSession.id`.
At most one packet exists per session, and a later successful packet build
replaces it. This identity is persistence metadata and is not added to the
canonical `StoredContextPacket` payload.

## 9. ToolPolicy

```yaml
phase: analyze
allowed:
  - search_code
  - read_file
  - find_symbol
blocked:
  - apply_patch
  - git_commit
limits:
  max_total_calls: 20
  max_same_call_repetition: 3
```
