# ADR-0012 — Select the Markdown Over-Budget Response Next

## Status

Accepted for Phase 4 work order only. The Markdown over-budget response
interface, policy, authority, outcomes, and implementation remain unresolved.

## Context

ADR-0005 through ADR-0011 remain authoritative. ADR-0008 defines and
implements the exact Unicode Markdown rendering. ADR-0009 defines and
implements full-packet Markdown accounting around one estimator call, with
exact source evidence, deterministic validation, and successful immutable
`within_budget` or `exceeds_budget` outcomes. ADR-0011 defines the production
Qwen3.5-27B estimator adapter, which is now implemented and tested directly at
the existing application seam.

The Markdown rendering and accounting path can therefore produce reproducible
production token evidence, but Phase 4 still has no accepted behavior for a
successful rendering whose accounting outcome is `exceeds_budget`. The Context
Builder exit criterion says packets remain below budget; immutable evidence of
an excess identifies the condition but does not decide what a caller may do
about it.

Three meaningful directions are now available:

1. specify the response to successful Markdown `exceeds_budget` evidence
2. specify the independent JSON renderer
3. specify production artifact provisioning and runtime composition

Opening JSON would create a second representation and later require its own
accounting while the first representation still has no accepted response to a
known excess. Runtime composition would expose production accounting through
configuration or CLI seams before callers have defined behavior for one of its
successful outcomes. Addressing the downstream Markdown decision first keeps
the next contract local to the completed rendering and accounting path and
advances the existing below-budget exit criterion without prematurely opening
another representation or deployment seam.

## Decision

The next Phase 4 architectural interface to specify will be the response to a
successful `ContextMarkdownTokenAccounting` whose `budget_outcome` is
`exceeds_budget`.

This is a work-order decision, not an over-budget response interface or policy.
It does not decide whether a future consumer fails closed, asks an upstream
planner for a different immutable source, produces a distinct rendering,
performs another explicitly accounted attempt, or exposes some other outcome.
It grants no authority to truncate, omit, reallocate, re-render, retry, mutate,
persist, or invoke a model. Those observable semantics, including termination,
failure, evidence, and ordering behavior, require a later accepted contract
before implementation.

The future specification must begin from the complete existing Markdown
accounting evidence. It must not reinterpret `exceeds_budget` as an estimator
failure, alter the accepted accounting object, discard its exact
`RenderedContextMarkdown` and `AggregatedContextSections` source chain, or
change ADR-0009's estimator invocation and validation behavior. If a later
contract authorizes a new source or rendering, the original accounting result
must remain immutable historical evidence and any new representation must
receive its own complete accounting evidence under an explicitly accepted
flow.

Existing upstream failures and Markdown estimation failures retain their
accepted meanings. This decision adds no handling or translation for them and
does not insert a consumer into any runtime flow.

The JSON direction remains subsequent and independent. A future JSON renderer
must consume `AggregatedContextSections` directly, preserve that exact source,
define its own representation, and obtain representation-specific accounting
evidence. Markdown budget evidence cannot establish JSON cost or fit.

Production artifact provisioning and composition also remain subsequent. The
Qwen adapter still requires one explicit absolute local artifact path, but this
decision adds no configuration field, environment lookup, CLI option,
bootstrap construction, lifecycle rule, download, or network behavior.

## Constraints

- `AggregatedContextSections` remains the direct canonical structured source
  for renderers; no behavior-free assembly wrapper is introduced.
- `RenderedContextMarkdown` and
  `canonical_context_markdown_accounting` version 1 remain unchanged.
- ADR-0009's upstream-failure bypass, exact Markdown evidence continuity,
  estimator identity checks, one-call rule, validation order, maximum
  traversal, and budget-fit calculations remain unchanged.
- `exceeds_budget` remains successful immutable accounting evidence and grants
  no mutation or retry authority.
- Existing section allocations, repository-input estimates, and
  remaining-capacity values retain their narrower meanings.
- JSON rendering and accounting remain independent and unresolved.
- `SerializedContext`, `ContextExplanation`, and `StoredContextPacket` version
  1 remain separate, unchanged, and pre-aggregation. Existing `TaskSession`
  ownership, cardinality, identity, lookup, and persistence decisions remain
  scoped only to that stored-packet contract.
- This decision adds no response implementation, runtime wiring, artifact
  provisioning, configuration or CLI behavior, JSON behavior, persistence,
  model invocation, or lineage change.

## Consequences

Positive:

- the next interface decision addresses the remaining outcome of the completed
  production Markdown accounting path before opening another representation
- the existing accounting result remains the immutable evidence seam rather
  than acquiring hidden mutation behavior
- future policy must make authority, evidence continuity, and termination
  explicit before any code changes
- JSON and deployment seams remain independently designable

Negative:

- callers still cannot respond automatically to an over-budget rendering
- machine-readable JSON rendering and accounting remain unavailable
- the production estimator remains manually constructible only until a
  separate runtime composition contract is accepted
