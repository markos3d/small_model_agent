# Phase 4 Markdown Renderer Decision Log

This is the append-only implementation decision log for the smallest direct Markdown
renderer slice governed by ADR-0008.

## 2026-08-03 — Placement of the renderer contract and use case

- Question or ambiguity: Should exact projection behavior live in an adapter, in the
  application service, or with the immutable rendered-result domain contract?
- Chosen answer: Keep the identity, rendered-result model, and pure exact-text projection in
  `smc.domain.context_markdown`; keep only request/result flow and failure pass-through in
  `smc.application.render_context_markdown`.
- Evidence or constraint: Existing section contracts place immutable identities, exact
  projections, and self-validation in the domain layer, while application modules coordinate
  one input to one result. Architecture rules prohibit outward domain dependencies. The output
  is a Unicode value rather than I/O, so it is not an adapter.
- Alternatives rejected: An export adapter would misclassify pure domain projection as I/O. A
  single application-only module would leave the immutable result unable to validate its exact
  source-derived text without reversing dependencies or duplicating behavior.
- Consequences or deferred work: The domain owns Markdown version 1 representation rules. Byte
  encoding, persistence, CLI exposure, and representation-specific accounting remain deferred.

## 2026-08-03 — Meaning of exact aggregate preservation

- Question or ambiguity: ADR-0008 requires both closed standalone result validation and
  preservation of the exact aggregate object supplied to the renderer, but a standalone model
  cannot know the identity of a prior request object.
- Chosen answer: The result contract requires an existing `AggregatedContextSections` instance
  (rather than reconstructing one from a mapping) and validates text by deriving it from that
  source. The renderer passes the request's successful aggregate instance directly into the
  result; tests assert object identity at that boundary.
- Evidence or constraint: Object identity is observable only while executing `render`; model
  validation can prove source type, canonical aggregate validity, supported renderer identity,
  media type, and exact projection, but cannot reconstruct historical caller identity.
- Alternatives rejected: Adding a wrapper, request reference, hidden identity token, or ownership
  field would violate the required result shape and direct-source constraint. Copying or rebuilding
  the aggregate would violate source-evidence continuity.
- Consequences or deferred work: Direct renderer calls preserve identity. Ordinary Pydantic
  serialization and later deserialization may create equal objects, which is outside this in-memory
  renderer contract and introduces no persistence semantics.

## 2026-08-03 — Reading the seven canonical sections

- Question or ambiguity: Should projection traverse the deeply nested source chain again or use
  the aggregate's canonical `sections` tuple?
- Chosen answer: Read and unpack `AggregatedContextSections.sections` directly in its validated
  canonical order.
- Evidence or constraint: ADR-0005 makes the aggregate the terminal direct renderer source, and
  its validator already proves exact section identity order and one shared source chain. Rewalking
  the chain would duplicate aggregation behavior.
- Alternatives rejected: A behavior-free assembly wrapper is explicitly prohibited. Rebuilding
  or independently sorting section views would weaken exact source continuity and ordering.
- Consequences or deferred work: The projection relies on the aggregate invariant and adds no
  fallback or reordering logic.

## 2026-08-03 — Inline rendering of approved pattern stack constraints

- Question or ambiguity: `Pattern` initially accepts any non-empty trimmed stack constraint, while
  ADR-0008 says values rendered in single-backtick spans cannot contain a backtick.
- Chosen answer: Render selected pattern stack constraints in the required single-backtick spans
  without adding escaping or renderer validation.
- Evidence or constraint: Approved-pattern selection parses constraints with the closed numeric
  comparator grammar; unsupported constraints produce `stack_constraint_unsupported` and cannot
  enter `SerializedApprovedPatternsSection.items`. Thus a valid renderer source contains only the
  supported grammar and no backticks.
- Alternatives rejected: Dynamic inline escaping would contradict ADR-0008's sole escaping rule.
  Revalidating pattern selection in the renderer would duplicate upstream policy and introduce a
  renderer-specific failure.
- Consequences or deferred work: The renderer remains total for valid aggregates and trusts the
  established approved-pattern invariant.

## 2026-08-03 — Exact output-contract prose

- Question or ambiguity: Whether to emit fixed prose unconditionally or project each preserved
  directive identity through an exact prose mapping.
- Chosen answer: Iterate the existing serialized directive tuples in source order and map each
  closed identity to ADR-0008's exact sentence.
- Evidence or constraint: ADR-0008 requires one entry for each existing directive in canonical
  order and forbids inference, omission, duplication, or reordering. Serialized output-contract
  validation already guarantees the complete canonical identities and ordering.
- Alternatives rejected: A single hard-coded block would happen to produce the same valid output
  but would not visibly consume each preserved directive. Rendering symbolic identity values would
  violate the required prose.
- Consequences or deferred work: Version 1 prose is explicit and exhaustive; future directive or
  prose changes require a new accepted renderer version.
