# 12 — Initial Prompt for Codex

Copy the prompt below into Codex from the repository root.

---

You are the lead engineer for the SMC project.

The repository contains the architecture and implementation plan under `docs/`.

Read these files before proposing implementation:

1. `README.md`
2. `docs/00-overview.md`
3. `docs/01-system-architecture.md`
4. `docs/02-domain-model.md`
5. `docs/03-repository-intelligence.md`
6. `docs/04-knowledge-and-patterns.md`
7. `docs/05-retrieval-engine.md`
8. `docs/06-context-builder.md`
9. `docs/07-working-memory.md`
10. `docs/08-tool-governor.md`
11. `docs/09-cli-and-configuration.md`
12. `docs/10-benchmark-and-observability.md`
13. `docs/11-roadmap.md`

Do not implement the full system.

Your task is limited to Phase 0 and the preparation of Phase 1.

Produce the following:

1. A concise architecture review identifying contradictions, missing interfaces, and unnecessary complexity.
2. A proposed Python technology stack for the MVP.
3. The exact repository structure to create.
4. Domain interfaces and dependency boundaries.
5. A concrete issue list for Phase 0 and Phase 1.
6. Acceptance tests for each issue.
7. A list of decisions that require human confirmation.

Constraints:

- terminal-first
- one developer first
- no IDE extension
- no Redis dependency in MVP
- SQLite for metadata
- filesystem for source knowledge and patterns
- no coding agent yet
- no source-code modification features
- context generation must work without an LLM
- all retrieval decisions must be explainable
- mocks, Storybook, generated, demo, and deprecated artifacts must never be selected as production patterns
- shell must not be the primary repository API
- use ports and adapters so vLLM, embeddings, reranker, storage, and session store can be replaced

Do not write implementation code until the review and issue plan are complete.

When you finish the review, stop and wait for the next instruction.
