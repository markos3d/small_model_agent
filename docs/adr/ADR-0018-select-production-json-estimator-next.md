# ADR-0018 — Select the Production JSON Estimator Next

## Status

Accepted for Phase 4 work order only. The production JSON estimator adapter,
algorithm, identity, configuration, and implementation remain unresolved.

## Context

ADR-0005 through ADR-0017 remain authoritative. ADR-0015 defines and now
implements the exact independent `canonical_context_json` version 1 renderer.
ADR-0017 defines `canonical_context_json_accounting` version 1 around one
`ContextJsonTokenEstimatorPort` call for the complete exact
`RenderedContextJson`, and that accounting interface is now implemented and
tested directly at the application seam with an injected test estimator.

The JSON path can preserve exact rendering and aggregate identity, validate
JSON-specific estimator evidence, derive the authoritative total context
maximum, and report immutable JSON-specific `within_budget` or
`exceeds_budget` evidence. It cannot yet obtain a production estimate.

Three meaningful independent JSON directions are now available:

1. select and define a production JSON token-estimator adapter
2. specify the response to a successful JSON `exceeds_budget` result
3. specify tokenizer-artifact provisioning and runtime composition

Completing the existing JSON estimator seam is the smallest next direction. It
can be specified against the exact completed rendering and accounting
contracts without adding source-changing authority, a new representation, or a
deployment seam. A production estimate also gives any later JSON over-budget
response concrete representation-specific evidence rather than test-only
counts.

Selecting the JSON over-budget response first is possible, but it would choose
downstream behavior before the independent JSON path has a production
estimation contract. Provisioning and runtime composition are broader still:
they require decisions about artifact ownership, placement, integrity,
configuration, construction, lifecycle, and failure exposure. Those deployment
decisions are not prerequisites for specifying the adapter that satisfies the
existing in-process port.

ADR-0011's Qwen Markdown adapter does not close the JSON decision. It consumes
`RenderedContextMarkdown`, returns Markdown estimator evidence, and has a
Markdown-specific identity. The JSON path may independently consider the same
tokenizer technology or target-model family in a later decision, but no
Markdown adapter, identity, estimate, configuration, or implementation can be
reused or promoted as JSON evidence.

## Decision

The next Phase 4 architectural interface to specify will be a production JSON
token-estimator adapter that directly satisfies the existing
`ContextJsonTokenEstimatorPort`.

This is a work-order decision only, not an adapter contract or implementation.
It does not select an estimation algorithm, tokenizer, target-model
relationship, artifact, artifact digest, dependency, configuration source,
estimator identity or version, initialization behavior, caching behavior,
Unicode behavior, invocation flags, token-count algorithm, exception policy,
or failure exposure. Those observable semantics require a later accepted
contract before implementation.

The future specification must consume the exact `RenderedContextJson` supplied
in one `ContextJsonTokenEstimateRequest`, estimate its complete unchanged
Unicode `text` exactly once through the existing JSON port, and return one
`ContextJsonTokenEstimate` preserving that same rendered object by identity and
the adapter's own complete JSON estimator identity. The estimate must cover
every renderer-owned delimiter, key, separator, quotation mark, escape,
projected value, empty collection, `null`, and final LF accepted by
`canonical_context_json` version 1.

The future adapter specification must remain JSON-specific. It must not call,
wrap, share, re-export, or promote the production Markdown estimator adapter or
its identity; consume Markdown rendering or accounting evidence; sum existing
section, repository-input, or Markdown estimates; parse and re-render the JSON;
or alter `canonical_context_json_accounting` version 1.

The JSON over-budget direction remains subsequent. Under ADR-0017,
`exceeds_budget` continues to be successful immutable JSON accounting evidence,
not a failure and not authority to truncate, omit, reallocate, re-render,
re-estimate, retry, fall back, recover, or select another representation.
ADR-0013's Markdown-only fail-closed response cannot consume or establish a
response for that JSON evidence.

The separate pre-aggregation `SerializedContext` -> `ContextExplanation` ->
`StoredContextPacket` version 1 lineage remains unchanged and disconnected.
Existing `TaskSession` ownership, cardinality, identity, lookup, persistence,
and replacement decisions remain scoped only to that lineage. No rendered,
estimated, or accounted JSON becomes a stored packet here.

## Constraints

- `canonical_context_json` version 1 and `RenderedContextJson` remain unchanged,
  Unicode, complete, and independent from Markdown.
- `canonical_context_json_accounting` version 1 retains its JSON-only port,
  request, estimate, identity, validation order, one-call rule, maximum
  traversal, failures, and budget outcomes.
- Existing upstream failures continue to bypass every JSON estimator
  interaction and pass through unchanged by identity.
- ADR-0009 Markdown accounting, ADR-0011's Markdown adapter contract, and
  ADR-0013's terminal Markdown response remain unchanged and supply no JSON
  implementation or evidence.
- This decision adds no production JSON estimator or adapter, algorithm,
  tokenizer or artifact selection, artifact provisioning, dependency,
  implementation, test, runtime wiring, persistence, encoding, packet bytes,
  configuration, CLI behavior, over-budget response, retry, fallback,
  recovery, truncation, omission, reallocation, mutation, re-rendering, model
  invocation, shared Markdown/JSON implementation, or lineage change.

## Consequences

Positive:

- the next decision completes the existing independent JSON accounting seam
  before opening downstream policy or deployment surfaces
- future production JSON estimates must retain the accepted rendering and
  accounting evidence chain
- the adapter's complete observable semantics must be accepted before code,
  dependencies, or artifacts are added
- Markdown implementation and evidence cannot silently become JSON behavior

Negative:

- production JSON estimation remains unavailable until the adapter contract is
  separately accepted and implemented
- the response to successful over-budget JSON evidence remains unresolved
- artifact provisioning, runtime composition, and bounded recovery remain
  future decisions
