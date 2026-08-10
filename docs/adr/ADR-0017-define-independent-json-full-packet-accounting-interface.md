# ADR-0017 — Define the Independent JSON Full-Packet Accounting Interface

## Status

Accepted for the independent JSON full-packet accounting interface.
Implementation, a production estimator adapter, and an over-budget JSON
response remain unresolved.

## Context

ADR-0005 through ADR-0016 remain authoritative. ADR-0005 makes
`AggregatedContextSections` the terminal structured source for rendering,
ADR-0006 requires representation-specific accounting after exact rendering,
and ADR-0015 defines `RenderedContextJson` as the complete Unicode
`canonical_context_json` version 1 representation. That renderer is now
implemented and tested directly at the application seam. ADR-0016 selects its
independent full-packet accounting interface as the next decision to specify.

The accepted JSON text includes every projected value and all renderer-owned
syntax, ASCII escaping, compact separators, and its final LF. Existing section
allocations and repository-input estimates do not measure that text. Markdown
estimates and accounting measure a different representation. None can be
summed, relabeled, or reused as evidence of the JSON token cost or budget fit.

The exact JSON rendering already preserves the accepted section-budget
allocation and its strict positive `maximum_context_tokens` through the exact
aggregate source chain. Accepting another maximum at the accounting request
would permit disconnected budget evidence. Reconstructing an equal rendering
or aggregate would likewise sever the in-process identity chain required by
ADR-0016.

Four viable designs were compared:

1. Define one JSON-specific accountant and estimator seam over the complete
   exact `RenderedContextJson`, with closed JSON-specific evidence.
2. Generalize Markdown and JSON behind shared representation-neutral
   accounting and estimator types.
3. Reuse the accepted Markdown estimate, accounting result, or estimator for
   JSON because both representations have the same aggregate source.
4. Estimate projected JSON values or sections separately and add an overhead
   allowance for JSON syntax.

The second and third designs erase the representation boundary established by
ADR-0006 and make evidence for one exact text appear valid for another. The
fourth does not measure the accepted complete rendering and cannot prove that
escaping, separators, or the final LF were included. The first design is the
smallest interface that preserves exact JSON evidence without changing the
independent Markdown path.

## Decision

### Accounting interface and outcomes

The first independent JSON full-packet accounting contract is
`canonical_context_json_accounting` version 1. Its closed immutable identity
type is `ContextJsonAccountingIdentity`, and its supported constant is
`CANONICAL_CONTEXT_JSON_ACCOUNTING_V1`.

`DeterministicContextJsonTokenAccountant.account` accepts one closed, immutable
`AccountContextJsonTokensRequest`. Its only field, `rendering_result`, is one
existing `ContextJsonRenderingResult`. The accountant receives one
`ContextJsonTokenEstimatorPort` when constructed. It has these outcomes:

- a successful `RenderedContextJson` and valid estimator response produce one
  immutable, closed `ContextJsonTokenAccounting`
- an invalid estimator response produces one immutable, closed
  `ContextJsonTokenEstimationFailure`
- an existing `RepositoryCandidateRetrievalFailure`,
  `RepositoryContextInputLoadingFailure`, or
  `RepositoryContextTokenEstimationFailure` is returned unchanged by object
  identity, without reading the JSON estimator identity or calling the JSON
  estimator

The return union is `ContextJsonTokenAccountingResult` and contains exactly
those five result types. Markdown rendering, accounting, estimation, and budget
response types are not members. Estimator exceptions are not translated,
retried, or added to this closed result union in version 1.

`ContextJsonTokenAccounting` contains only:

- `source_rendered_context`: the exact successful `RenderedContextJson` object
  supplied through the request
- `accounting_identity`: `canonical_context_json_accounting` version 1
- `estimator_identity`: the identity returned by the supplied JSON estimator
  port
- `maximum_context_tokens`: the exact total context maximum preserved by the
  rendered aggregate's repository-evidence source chain
- `estimated_tokens`: the one valid non-negative estimate for the complete
  `RenderedContextJson.text`
- `budget_outcome`: exactly `within_budget` or `exceeds_budget`
- `remaining_tokens`: the non-negative difference for a within-budget result,
  otherwise absent
- `excess_tokens`: the strict positive difference for an exceeds-budget result,
  otherwise absent

The accounting result repeats no JSON text, media type, renderer identity,
aggregate, section, or allocation field. The complete exact text, including
all syntax, escapes, separators, and final LF, remains available through
`source_rendered_context.text`. The exact aggregate remains available through
`source_rendered_context.source_context_sections`. The accountant must pass
the request's exact rendering object into the accounting or estimation-failure
result; reconstruction or equality-only substitution does not satisfy this
application-seam continuity requirement. Because the renderer already retains
the request's exact aggregate object, preserving the rendering object also
preserves that exact aggregate by identity.

Closed validation rejects an unsupported accounting identity, a source other
than an existing exact `RenderedContextJson`, a maximum disconnected from that
source chain, an invalid estimate, or inconsistent fit evidence.

### JSON token-estimator seam

Define the in-process application port `ContextJsonTokenEstimatorPort`. Its
interface is:

```python
@property
def identity(self) -> ContextJsonTokenEstimatorIdentity: ...


def estimate(
    self,
    request: ContextJsonTokenEstimateRequest,
) -> ContextJsonTokenEstimate: ...
```

`ContextJsonTokenEstimatorIdentity` is closed and immutable and contains a
validated lower-snake-case `name` and strict positive integer `version`. The
identity names the complete JSON estimation contract, including any tokenizer,
target-model relationship, configuration, or approximation rule. Changing any
of those semantics requires a different identity or version. Version 1 adds no
separate model identifier and performs no model invocation.

`ContextJsonTokenEstimateRequest` is an immutable in-process value whose only
field is `source_rendered_context`, the exact `RenderedContextJson` object. The
port therefore receives the JSON renderer identity, exact `application/json`
media type, complete Unicode text, and exact aggregate source together.
`ContextJsonTokenEstimate` contains only the JSON estimator identity, that exact
rendered-context object, and `estimated_tokens`, which may be a non-negative
strict integer or `None`.

For a successful rendering, the accountant reads the estimator identity once,
constructs one request containing the existing rendering object, and calls the
JSON estimator exactly once. The estimator must estimate the complete exact
`RenderedContextJson.text` in that one call. This includes every opening and
closing delimiter, key, colon, comma, quotation mark, JSON escape sequence,
compact separator, projected value, empty collection representation, `null`,
and the final LF selected by ADR-0015.

The accountant does not split the text, estimate sections or values, sum prior
estimates, add a syntax allowance, normalize or trim text, remove the final LF,
parse and serialize JSON again, encode text, create packet bytes, or invoke the
Markdown estimator. A valid estimator response must preserve the port's
identity and the exact request rendering object and contain a non-negative
strict integer estimate.

No JSON estimator adapter, tokenizer, target model, or estimation algorithm is
selected here. The existing repository-input estimator and Qwen Markdown
estimator adapter are not reused or promoted: they describe different input
and evidence contracts. A future JSON estimator adapter may independently
select the same tokenizer technology or target-model family only through a
separate accepted decision and its own JSON estimator identity.

### Estimation failures and validation order

`ContextJsonTokenEstimationFailureCode` contains exactly:

- `inconsistent_estimator_identity`
- `inconsistent_rendered_context_evidence`
- `missing_estimate`
- `invalid_estimate`
- `negative_estimate`

`ContextJsonTokenEstimationFailure` contains only the exact
`source_rendered_context`, the JSON estimator port identity, and one failure
code. Estimator response validation occurs in the listed order, so one invalid
response produces one deterministic first failure. Inconsistent rendered
evidence means the response does not contain the same rendering object by
identity; value equality is insufficient. Missing means `None`; invalid means
a value that is not a strict integer, including a boolean; negative applies
only after strict-integer validation.

This failure is new downstream JSON evidence. It does not replace, wrap,
translate, or reclassify an existing repository retrieval, loading, or
input-estimation failure. Invalid request, identity, accounting, or result
construction remains a contract-validation exception rather than a member of
the result union. Unexpected estimator or programmer exceptions remain outside
the closed result union and are not caught, translated, retried, or converted
to an existing failure.

### Maximum traversal and budget-fit semantics

The accountant derives `maximum_context_tokens` from the exact rendered
source, following this accepted chain:

```text
RenderedContextJson.source_context_sections
  -> sections[4]
  -> SerializedRepositoryEvidenceSection.source_excerpt_plan
  -> source_representation_plan
  -> source_handoff
  -> source_section_budget_allocation
  -> maximum_context_tokens
```

This is the same authoritative upstream total context maximum preserved by the
aggregate and used by Markdown accounting; it is shared allocation evidence,
not a reused representation estimate or accounting outcome. The request accepts
no second maximum, model window, output reserve, section allocation,
repository capacity, Markdown accounting result, or Markdown budget response.

If `estimated_tokens <= maximum_context_tokens`, the result uses the
JSON-specific `ContextJsonBudgetOutcomeCode.WITHIN_BUDGET`,
`remaining_tokens` is the exact difference, and `excess_tokens` is absent. If
the estimate is greater, the result uses
`ContextJsonBudgetOutcomeCode.EXCEEDS_BUDGET`, `remaining_tokens` is absent,
and `excess_tokens` is the exact strict positive difference. Exact fit is
within budget with zero remaining tokens.

An `exceeds_budget` JSON result is successful immutable accounting evidence,
not a failure, not an admissibility response, and not permission to change the
rendering. Version 1 selects no response to that result. In particular,
ADR-0013's `ContextMarkdownBudgetExceededFailure` cannot consume it and does not
establish JSON fallback, retry, recovery, or rejection behavior.

### Dispatch and preserved boundaries

The accountant performs exactly one ordered dispatch:

1. return an existing `RepositoryCandidateRetrievalFailure` unchanged by
   identity
2. return an existing `RepositoryContextInputLoadingFailure` unchanged by
   identity
3. return an existing `RepositoryContextTokenEstimationFailure` unchanged by
   identity
4. account for one successful exact `RenderedContextJson`

An upstream failure is not traversed, wrapped, translated, revalidated as a
rendering, inspected for recovery, or supplied to the estimator. The
accountant does not read the estimator identity on those paths. One successful
invocation has exactly one estimator call and no loop, fallback, alternate
representation, or recovery branch.

ADR-0009 remains unchanged. Markdown accounting continues to use its own
`ContextMarkdownTokenEstimatorPort`, identities, request, estimate, validation
order, accounting types, and budget outcome. It still consumes and preserves
the exact `RenderedContextMarkdown`, derives the accepted maximum through its
own specified traversal, and calls its estimator exactly once only after a
successful Markdown rendering. No JSON type, estimate, failure, accounting
result, or budget outcome is evidence for Markdown, and no Markdown equivalent
is evidence for JSON.

ADR-0013 remains unchanged. Its response is terminal and fail-closed only for
successful over-budget Markdown accounting, retains the exact Markdown
accounting object by identity, and grants no JSON invocation, retry, fallback,
recovery, or source-changing authority.

The separate pre-aggregation `SerializedContext` -> `ContextExplanation` ->
`StoredContextPacket` version 1 lineage remains unchanged and disconnected.
Existing `TaskSession` ownership, cardinality, identity, lookup, persistence,
and replacement decisions remain scoped only to that lineage. A rendered or
accounted JSON context is not a stored packet and receives no persistence
identity or ownership here.

### Authorized next slice and excluded scope

The smallest following slice may implement and test this exact JSON accounting
interface directly at the application seam, using a test JSON estimator. That
authorization includes only the closed JSON accounting domain contracts, the
JSON estimator application port values and protocol, the deterministic JSON
accountant, and direct unit tests of the behavior specified here.

This decision does not authorize or implement a production JSON estimator or
adapter, tokenizer or artifact selection, artifact provisioning, dependency
change, runtime composition or wiring, persistence, ownership, encoding,
packet bytes, configuration, CLI behavior, model invocation, over-budget JSON
response, retry, fallback, recovery, truncation, omission, reallocation,
mutation, re-rendering, or lineage change. It does not authorize sharing an
implementation with Markdown accounting or changing any existing Markdown
module, contract, adapter, response, or test.

No domain model, application port, accountant, adapter, implementation helper,
test, dependency, fixture, runtime composition, persistence mapping, or CLI
registration is added in this decision-only slice.

## Consequences

Positive:

- JSON accounting measures the complete exact accepted JSON Unicode text in one
  JSON-specific estimator call
- the rendering, renderer identity, media type, exact aggregate, estimator
  identity, authoritative maximum, estimate, and fit remain one continuous
  evidence chain
- syntax, escaping, separators, empty values, and the final LF cannot disappear
  behind section or Markdown estimates
- upstream failures preserve their existing identities and bypass all JSON
  estimator interaction
- Markdown accounting and its terminal response remain closed and independent

Negative:

- no JSON accounting result exists until the separately authorized interface
  implementation is completed
- no production JSON token estimate exists until a separate adapter decision
  is accepted and implemented
- a successful over-budget JSON result has no accepted response policy
- runtime composition, artifact provisioning, and bounded recovery remain
  future work
