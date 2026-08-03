# ADR-0009 — Define the Markdown Full-Packet Accounting Interface

## Status

Accepted for the Markdown full-packet accounting interface. Implementation and
any production estimator adapter remain unresolved.

## Context

ADR-0005 makes `AggregatedContextSections` the terminal structured source for
rendering. ADR-0006 requires representation-specific accounting to consume one
complete accepted rendering and retain that exact rendering and aggregate as
evidence. ADR-0007 selects Markdown first, and ADR-0008 defines
`RenderedContextMarkdown` as the exact Unicode `canonical_context_markdown`
version 1 representation. That renderer is now implemented.

The existing repository-input estimates and section allocations do not measure
the rendered Markdown. They exclude headings, labels, fences, separators,
empty-section markers, and renderer-owned whitespace. Summing them would not
account for the complete representation and would erase the estimator evidence
needed to interpret the result.

The rendered source chain already preserves the accepted section-budget
allocation, including its strict positive `maximum_context_tokens`. Supplying a
second maximum to accounting would permit disconnected budget evidence. The
next unblocked Phase 4 slice is therefore one Markdown-specific interface that
estimates the exact rendered text once and compares that estimate with the
preserved total context maximum.

## Decision

### Accounting interface and outcomes

The first Markdown full-packet accounting contract is
`canonical_context_markdown_accounting` version 1. Its closed immutable identity
type is `ContextMarkdownAccountingIdentity`, and its supported constant is
`CANONICAL_CONTEXT_MARKDOWN_ACCOUNTING_V1`.

`DeterministicContextMarkdownTokenAccountant.account` accepts one closed,
immutable `AccountContextMarkdownTokensRequest`. Its only field,
`rendering_result`, is one existing `ContextMarkdownRenderingResult`. The
accountant receives one `ContextMarkdownTokenEstimatorPort` when constructed.
It has these outcomes:

- a successful `RenderedContextMarkdown` and valid estimator response produce
  one immutable, closed `ContextMarkdownTokenAccounting`
- an invalid estimator response produces one immutable, closed
  `ContextMarkdownTokenEstimationFailure`
- an existing `RepositoryCandidateRetrievalFailure`,
  `RepositoryContextInputLoadingFailure`, or
  `RepositoryContextTokenEstimationFailure` is returned unchanged by identity,
  without reading the estimator identity or calling the estimator

The return union is named `ContextMarkdownTokenAccountingResult` and contains
exactly those five result types. Estimator exceptions are not translated,
retried, or added to this closed result union in version 1.

`ContextMarkdownTokenAccounting` contains only:

- `source_rendered_context`: the exact successful `RenderedContextMarkdown`
  supplied through the request
- `accounting_identity`: `canonical_context_markdown_accounting` version 1
- `estimator_identity`: the identity returned by the supplied estimator port
- `maximum_context_tokens`: the exact total context maximum preserved by the
  rendered aggregate's repository-evidence source chain
- `estimated_tokens`: the one valid non-negative estimate for the complete
  `RenderedContextMarkdown.text`
- `budget_outcome`: exactly `within_budget` or `exceeds_budget`
- `remaining_tokens`: the non-negative difference for a within-budget result,
  otherwise absent
- `excess_tokens`: the strict positive difference for an exceeds-budget result,
  otherwise absent

The accounting result repeats no text field. Its exact Markdown text remains
available through `source_rendered_context.text`, and its complete aggregate
remains available through
`source_rendered_context.source_context_sections`. Closed validation rejects an
unsupported accounting identity, a source other than an existing exact
`RenderedContextMarkdown`, a maximum disconnected from that source chain, an
invalid estimate, or inconsistent fit evidence.

### Markdown token-estimator seam

Define the in-process application port
`ContextMarkdownTokenEstimatorPort`. Its interface is:

```python
@property
def identity(self) -> ContextMarkdownTokenEstimatorIdentity: ...


def estimate(
    self,
    request: ContextMarkdownTokenEstimateRequest,
) -> ContextMarkdownTokenEstimate: ...
```

`ContextMarkdownTokenEstimatorIdentity` is closed and immutable and contains a
validated lower-snake-case `name` and strict positive integer `version`. The
identity names the complete estimation contract, including any tokenizer,
target-model relationship, configuration, or approximation rule. Changing any
of those semantics requires a different identity or version. Version 1 adds no
separate model identifier and performs no model invocation.

`ContextMarkdownTokenEstimateRequest` is an immutable in-process value whose
only field is the exact `RenderedContextMarkdown`. The port therefore receives
the renderer identity, media type, exact Unicode text, and complete aggregate
source together. `ContextMarkdownTokenEstimate` contains only the estimator
identity, that exact rendered-context object, and `estimated_tokens`, which may
be a non-negative strict integer or `None`.

The accountant calls the estimator exactly once for a successful rendering. It
does not split the text, estimate sections, sum prior values, normalize text,
encode text, or create packet bytes. A valid response must preserve the port's
identity and the exact request object and must contain a non-negative strict
integer estimate.

No estimator adapter or estimation algorithm is selected here. In particular,
the existing repository-input UTF-8-byte heuristic and its identity are not
reused or promoted: they describe a different input and evidence contract. A
future Markdown estimator adapter may be deterministic, tokenizer-backed, or
model-specific, but it must satisfy this Unicode-text seam under its own
identity.

### Estimation failures

`ContextMarkdownTokenEstimationFailureCode` contains exactly:

- `inconsistent_estimator_identity`
- `inconsistent_rendered_context_evidence`
- `missing_estimate`
- `invalid_estimate`
- `negative_estimate`

`ContextMarkdownTokenEstimationFailure` contains the exact
`source_rendered_context`, the estimator port identity, and one failure code.
Validation is performed in the order listed above, so one response produces one
deterministic first failure. This is new downstream evidence; it does not
replace, wrap, or reclassify an existing upstream failure.

### Budget-fit semantics

The accountant derives `maximum_context_tokens` from the successful rendering's
preserved source chain. The request accepts no second maximum, full model
window, output reserve, section allocation, or repository capacity.

If `estimated_tokens <= maximum_context_tokens`, the result is
`within_budget`, `remaining_tokens` is their exact difference, and
`excess_tokens` is absent. Otherwise the result is `exceeds_budget`,
`remaining_tokens` is absent, and `excess_tokens` is their exact positive
difference. Exact fit is within budget with zero remaining tokens.

An exceeds-budget result is successful accounting evidence, not a failure and
not permission to alter the rendering. Version 1 does not truncate, omit,
reallocate, re-render, retry, select another representation, or invoke a model.
Any policy that reacts to an exceeds-budget result requires a later accepted
contract.

### Scope of this decision

The smallest following slice may implement and test this interface directly,
using a test estimator at the application seam. A production estimator adapter
and its concrete identity remain separate future work.

This decision adds no JSON behavior, shared Markdown/JSON implementation,
encoding, packet bytes, persistence, ownership, explanation integration, CLI
behavior, model invocation, or changes to the existing `SerializedContext` →
`ContextExplanation` → `StoredContextPacket` version 1 lineage. JSON rendering
and accounting remain independent future interfaces and cannot use Markdown
accounting as evidence of their own token cost or budget fit.

## Consequences

Positive:

- full-packet accounting measures the exact Unicode Markdown representation in
  one estimator call
- the rendered text, renderer identity, complete aggregate, estimator identity,
  maximum, estimate, and fit remain connected evidence
- the authoritative total context maximum is derived rather than duplicated at
  the request seam
- upstream failures retain their existing identities and bypass the estimator
- over-budget evidence is explicit without inventing mutation policy

Negative:

- no Markdown accounting result exists until the interface is implemented
- no production token estimate exists until a Markdown estimator adapter is
  selected and implemented
- callers cannot yet recover automatically from an exceeds-budget rendering
- JSON rendering and accounting remain unresolved
