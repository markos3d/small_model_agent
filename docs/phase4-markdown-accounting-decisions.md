# Phase 4 Markdown Accounting Implementation Decisions

This focused log records implementation decisions for the direct Markdown full-packet
accounting slice governed by ADR-0009.

## 2026-08-03 — Authoritative maximum traversal

- Question: Which preserved occurrence of `maximum_context_tokens` should accounting read?
- Decision: Traverse the rendered aggregate's canonical repository-evidence section to its
  `RepositoryEvidenceSectionBudgetHandoff.source_section_budget_allocation` and read the
  allocation's `maximum_context_tokens`.
- Basis: The allocation is the authoritative source that derives the context maximum from the
  full model window and output reserve. Later repository-evidence values preserve it but do not
  own it. Reading the allocation prevents a duplicated request value or a narrower repository
  capacity from becoming full-packet evidence.
- Consequence: Accounting validation repeats the traversal and rejects a supplied maximum that
  is disconnected from the exact rendered source. No new maximum field or wrapper is introduced.

## 2026-08-03 — Exact in-process continuity checks

- Question: How should the estimator's "exact rendered-context object" requirement be enforced?
- Decision: The estimator request carries the existing `RenderedContextMarkdown` instance, and
  response validation compares its source with that instance by object identity (`is`). The
  accounting result and estimation failure receive the same original instance directly.
- Basis: Equality could accept a reconstructed rendering and sever in-process evidence
  continuity even when all values happen to match. Pydantic result validation can prove that an
  existing rendering is internally exact, while the accountant is the boundary that can prove
  continuity with the request.
- Consequence: Serialization and later reconstruction remain outside this slice; no persistence,
  hidden identity, ownership field, or request reference is added.

## 2026-08-03 — Estimator values remain permissive evidence at the port

- Question: Should the estimator result value reject invalid estimates during construction?
- Decision: Keep the frozen port result typed as `int | None` without runtime validation, then
  validate identity, source continuity, missingness, strict integer type, and negativity in the
  exact ADR-0009 order inside the accountant.
- Basis: Invalid estimator responses are required inputs to five closed failure outcomes. Eager
  result-model validation would raise instead of producing deterministic failure evidence.
- Consequence: Successful accounting stores a Pydantic-validated non-negative strict integer;
  booleans and non-integers deterministically produce `invalid_estimate`.
