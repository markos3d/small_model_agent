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

## 4. Candidate generation

Candidate sources:

- lexical search
- embedding similarity
- same-module graph neighbors
- symbol references
- approved pattern intents
- applicable knowledge metadata
- Git co-change edges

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
