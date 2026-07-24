# ADR-0003 — Filter by Quality Before Similarity Ranking

## Status

Accepted.

## Context

Embedding similarity can rank mock, demo, Storybook, generated, or deprecated code above valid production examples.

## Decision

Apply hard metadata and policy filters before hybrid scoring and reranking.

Forbidden production-pattern sources include:

- mock
- demo
- Storybook
- generated
- deprecated, unless explicitly requested

## Consequences

The system may exclude a semantically excellent example, but it avoids copying invalid production behavior.

Retrieval explanations must record high-scoring excluded candidates.
