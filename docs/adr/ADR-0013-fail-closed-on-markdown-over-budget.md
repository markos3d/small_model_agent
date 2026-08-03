# ADR-0013 — Fail Closed on Markdown Over-Budget Accounting

## Status

Accepted for the Markdown over-budget response contract. Implementation and
runtime integration remain unresolved.

## Context

ADR-0005 through ADR-0012 remain authoritative. In particular, ADR-0009
defines `ContextMarkdownTokenAccounting` as successful immutable evidence for
both `within_budget` and `exceeds_budget`, preserves the exact
`RenderedContextMarkdown` and `AggregatedContextSections` source chain, and
fixes upstream-failure bypass, one estimator call, validation order, and
budget-fit calculations. ADR-0012 selects the response to a successful
`exceeds_budget` result as the next interface to specify without granting any
response authority.

The response boundary must prevent an over-budget Markdown representation from
being treated as admissible while keeping the original accounting meaning and
evidence intact. The smallest useful boundary must also define what happens to
the other members of `ContextMarkdownTokenAccountingResult`; otherwise a
caller would have to inspect or translate failures before invoking it and could
change the accepted upstream ordering.

Four viable response designs were compared:

1. Fail closed with one typed terminal response that retains the exact
   over-budget accounting evidence.
2. Return a bounded recovery request to an upstream planner, authorizing a new
   immutable source, rendering, and accounting attempt.
3. Alter the existing Markdown directly through truncation or omission and
   account for the altered representation.
4. Return the original `exceeds_budget` accounting result unchanged and leave
   every caller to decide whether it is admissible.

The second design could eventually preserve evidence, but it must first define
which upstream component may change which sections, which rules may never be
removed, how allocation changes, how attempts are ordered and retained, and
what finite bound guarantees termination. Selecting it here would make the
response contract own unresolved planning policy. The third design combines
policy, rendering, and accounting, contradicts the exact version 1 renderer,
and risks losing the original evidence. The fourth adds no enforceable response
and permits different callers to cross the budget boundary differently.

A typed fail-closed response is therefore the only design that establishes the
below-budget boundary without granting content-changing authority. An exception
was considered for that design but rejected: over-budget accounting is an
expected successful input, so a closed result keeps the response deterministic
and inspectable without reclassifying it as estimator execution failure.

## Decision

### Interface and identity

The first Markdown budget-response contract is
`fail_closed_context_markdown_budget_response` version 1. Its closed immutable
identity type is `ContextMarkdownBudgetResponseIdentity`, and its supported
constant is `FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1`.

`FailClosedContextMarkdownBudgetResponder.respond` accepts one closed,
immutable `RespondToContextMarkdownBudgetRequest`. Its only field,
`accounting_result`, is one existing `ContextMarkdownTokenAccountingResult`.
The responder has no injected port, callback, policy hook, clock, random source,
or mutable state.

The return union is `ContextMarkdownBudgetResponseResult` and contains exactly:

- `ContextMarkdownTokenAccounting`
- `ContextMarkdownBudgetExceededFailure`
- `ContextMarkdownTokenEstimationFailure`
- `RepositoryCandidateRetrievalFailure`
- `RepositoryContextInputLoadingFailure`
- `RepositoryContextTokenEstimationFailure`

No other success, failure, instruction, exception translation, or attempt type
is part of version 1.

### Successful within-budget response

When `accounting_result` is a `ContextMarkdownTokenAccounting` whose
`budget_outcome` is `within_budget`, the responder returns that exact accounting
object unchanged by identity. It creates no acceptance wrapper and repeats no
accounting, rendering, or source evidence.

This pass-through establishes only that the budget responder did not reject
the accounting result. It grants no persistence, model-invocation, encoding,
packet, CLI, or other downstream authority.

### Terminal exceeds-budget failure

When `accounting_result` is a `ContextMarkdownTokenAccounting` whose
`budget_outcome` is `exceeds_budget`, the responder returns one immutable,
closed `ContextMarkdownBudgetExceededFailure`. It contains only:

- `response_identity`, equal to
  `FAIL_CLOSED_CONTEXT_MARKDOWN_BUDGET_RESPONSE_V1`
- `source_accounting`, the exact over-budget
  `ContextMarkdownTokenAccounting` object supplied through the request

The failure repeats no renderer identity, estimator identity, Markdown text,
maximum, estimate, excess, aggregate, or section evidence. Every one of those
values remains reachable through `source_accounting`, including the exact
`source_rendered_context` object and its exact `source_context_sections`.
Closed validation rejects an unsupported response identity, a source that is
not an existing exact `ContextMarkdownTokenAccounting`, or a source whose
outcome is not `exceeds_budget`. The responder must pass the request's exact
accounting object into the failure; reconstruction or equality-only
substitution does not satisfy the application-seam continuity requirement.

The new value is a failure only at the budget-response boundary. Its nested
`source_accounting` remains successful ADR-0009 accounting evidence and is not
an estimator failure, mutated accounting result, or failed estimate. The
failure is terminal for version 1: the responder returns it immediately and no
representation from that invocation is admissible beyond this boundary.

### Existing failure behavior and ordering

Existing failures are returned unchanged by object identity:

- `RepositoryCandidateRetrievalFailure`
- `RepositoryContextInputLoadingFailure`
- `RepositoryContextTokenEstimationFailure`
- `ContextMarkdownTokenEstimationFailure`

They are not wrapped, translated, inspected for recovery, or replaced with a
budget failure. No `ContextMarkdownBudgetExceededFailure` may be constructed
without a successful over-budget accounting object.

The responder performs exactly one ordered dispatch:

1. pass an existing repository retrieval, loading, or input-estimation failure
   through by identity
2. pass an existing Markdown token-estimation failure through by identity
3. return a successful `within_budget` accounting object by identity
4. create one terminal failure for a successful `exceeds_budget` accounting
   object

The order preserves the established upstream-failure boundary and makes the
response independent of union-validation or subtype ordering. Because the
request contains one already completed accounting result, the responder never
reads estimator identity, calls an estimator, traverses the Markdown source,
or recomputes budget evidence for an upstream or Markdown estimation failure.

### Authority and termination

Version 1 owns only the authority to admit an already successful
`within_budget` accounting result or reject an already successful
`exceeds_budget` accounting result. It has no authority to:

- truncate, omit, reorder, replace, or rewrite content
- change section allocations or reallocate capacity
- reconstruct or mutate an aggregate, rendering, accounting result, or failure
- render, estimate, or account again
- retry this responder or request another attempt
- select a different renderer, estimator, representation, or model
- persist, encode, invoke a model, or perform I/O

One invocation consumes one existing result and synchronously returns one
result after that single dispatch. It has no loop, attempt counter, recursive
call, fallback, or collaborator interaction. An `exceeds_budget` input always
terminates in exactly one `ContextMarkdownBudgetExceededFailure`; therefore
termination does not depend on content size, excess size, configuration, or an
external component.

Any future recovery contract must consume the complete terminal failure or its
exact `source_accounting`, retain the original attempt as immutable historical
evidence, name the authority that may create a different immutable source, and
give every new rendering its own complete accounting evidence. It must also
define a finite attempt bound and terminal outcome before any recovery is
implemented. This decision grants none of that authority.

### Preserved contracts and excluded scope

ADR-0009 remains unchanged. Its accountant still invokes its estimator exactly
once only after successful rendering, validates responses in the accepted
order, derives the authoritative maximum from the preserved source chain, and
produces successful immutable `within_budget` or `exceeds_budget` evidence.
The new responder is a later consumer and cannot cause another accounting call.

Existing upstream failures still bypass rendering and accounting estimator
interaction at their established seams. This contract merely preserves those
same objects if they are supplied through the completed accounting-result
union; it does not wire the responder into that flow.

This decision defines no runtime wiring, artifact provisioning, configuration
or CLI behavior, JSON rendering or accounting, persistence integration, model
invocation, encoding, or packet bytes. It neither changes nor connects the
separate pre-aggregation `SerializedContext` → `ContextExplanation` →
`StoredContextPacket` version 1 lineage. Existing `TaskSession` ownership,
cardinality, identity, lookup, and persistence decisions remain scoped only to
that lineage.

No response implementation, domain model, application module, test, or
dependency is added in this slice. The smallest following slice may implement
and test this exact contract directly at the application seam.

## Consequences

Positive:

- an over-budget Markdown representation cannot cross the response boundary as
  an admissible result
- the original successful accounting, exact Markdown, aggregate, estimator,
  maximum, estimate, and excess remain one immutable evidence chain
- existing upstream and Markdown estimation failures preserve identity and
  ordering without new interaction
- response termination is immediate and does not depend on an unspecified
  recovery policy
- future recovery authority cannot be inferred from this fail-closed boundary

Negative:

- version 1 cannot produce a below-budget representation from over-budget input
- callers receive a terminal response until a separate bounded recovery
  contract is accepted and implemented
- the Context Builder exit criterion is enforced at this boundary by rejection,
  not yet achieved through automatic recovery
- implementation and runtime composition remain future work
