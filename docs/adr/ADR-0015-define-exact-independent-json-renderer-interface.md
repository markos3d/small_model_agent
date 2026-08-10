# ADR-0015 — Define the Exact Independent JSON Renderer Interface

## Status

Accepted for the independent JSON renderer interface. Renderer implementation
and JSON full-packet accounting remain unresolved.

## Context

ADR-0005 through ADR-0014 remain authoritative. ADR-0005 makes one successful
`AggregatedContextSections` the direct terminal structured source for every
renderer. ADR-0006 requires representation-specific accounting to consume an
exact completed rendering. ADR-0008 through ADR-0013 define and implement the
independent Markdown path, including immutable full-packet accounting and a
terminal fail-closed response. ADR-0014 selects the independent JSON renderer
as the next interface to specify without defining any JSON behavior.

The JSON seam must be exact enough to implement and test without allowing the
Markdown representation, its accounting, or its terminal budget response to
become an implicit source or policy input. It must also distinguish the
machine-facing context projection from the aggregate's internal planning and
source-chain objects. Dumping those internal objects would expose duplicated
historical evidence as model context and would make changes to upstream domain
models accidental JSON representation changes.

Four viable designs were compared:

1. Render one dedicated, versioned JSON text projection directly from the seven
   canonical section values and retain the exact aggregate beside that text.
2. Serialize the complete `AggregatedContextSections` domain object, including
   nested planner, selection, accounting, and source-chain objects.
3. Convert the accepted Markdown text or a Markdown-oriented intermediate
   structure into JSON.
4. Return an immutable JSON value tree and defer its text serialization to a
   later consumer.

The second design is mechanically lossless but makes domain implementation
shape public representation, repeats extensive evidence, and risks presenting
narrow upstream token values as JSON accounting. The third design contradicts
representation independence and would allow Markdown omissions, normalization,
or failures to control JSON. The fourth keeps a structured value but leaves the
actual whitespace, escaping, text boundary, and future accounting input
unresolved. The first design gives JSON its own small observable schema while
retaining lossless evidence through the exact aggregate rather than by copying
every internal object into the payload.

## Decision

### Interface, source, identity, and version

The first independent JSON renderer is `canonical_context_json` version 1. Its
closed immutable identity type is `ContextJsonRendererIdentity`, and its only
supported constant is `CANONICAL_CONTEXT_JSON_RENDERER_V1`.

`DeterministicContextJsonRenderer.render` accepts one closed, immutable
`RenderContextJsonRequest`. Its only field, `context_sections_result`, is one
existing `ContextSectionsAggregationResult`. No Markdown rendering, Markdown
accounting, Markdown budget response, estimator, serializer port, callback,
clock, random source, configuration value, or mutable state is accepted.

The return union is `ContextJsonRenderingResult` and contains exactly:

- `RenderedContextJson`
- `RepositoryCandidateRetrievalFailure`
- `RepositoryContextInputLoadingFailure`
- `RepositoryContextTokenEstimationFailure`

A successful `AggregatedContextSections` produces one immutable, closed
`RenderedContextJson`. Each existing upstream failure is returned unchanged by
object identity. No Markdown result or failure, including
`ContextMarkdownBudgetExceededFailure`, is a request or result member.

`RenderedContextJson` contains only:

- `source_context_sections`: the exact successful `AggregatedContextSections`
  object supplied through the request
- `renderer_identity`: `canonical_context_json` version 1
- `media_type`: the exact string `application/json`
- `text`: the complete deterministic version 1 JSON Unicode Python `str`

The renderer must assign the request's exact aggregate object to
`source_context_sections`; reconstruction or equality-only substitution does
not satisfy the application-seam continuity requirement. The result repeats no
aggregation, section, allocation, estimator, accounting, Markdown, or budget
evidence. All source evidence remains reachable through the exact aggregate.

### Version 1 JSON value projection

The version 1 root is one JSON object with exactly these keys in this order:

1. `task`
2. `mandatory_rules`
3. `architecture_constraints`
4. `approved_patterns`
5. `repository_evidence`
6. `warnings`
7. `output_contract`

The renderer reads the seven objects already present in
`AggregatedContextSections.sections` in their accepted canonical order. It does
not call a section planner or serializer, follow an alternative source-chain
route to reconstruct a section, or sort a source collection again.

`task` is an object with keys in this order:

```json
{"text":"<task_text>","classification":{"stack":"<stack>","intent":"<intent>","artifact_target":"<artifact_target>","feature_module":null,"risk":"<risk>"}}
```

Each placeholder is replaced with the corresponding source scalar.
`feature_module` is its source string when present and JSON `null` when absent.
Classification reasons are not projected in version 1 and remain reachable
through `source_context_sections`.

`mandatory_rules` is an array with one object per existing mandatory-rule item
in source order. Every object has exactly these keys in this order:

```text
section_order, id, kind, priority, status, origin, source, content
```

`architecture_constraints` is an array with one object per existing
architecture item in source order and uses the same exact key order. Scope,
tags, validity dates, and mandatory-rule overlap evidence are not projected in
version 1. They remain in the preserved aggregate and are neither evaluated nor
described by the renderer.

`approved_patterns` is an array with one object per existing approved-pattern
item in source order. Every object has exactly these keys in this order:

```text
section_order, id, name, status, quality, intents, stack, provenance,
allowed_copy, prohibited_copy, constraints, metadata_path, source_paths
```

`intents`, `allowed_copy`, `prohibited_copy`, `constraints`, and `source_paths`
are arrays retaining source order. `stack` is an object retaining its already
canonical source mapping order. `provenance` is an object with exactly
`repository` and `commit`, in that order. Pattern validity dates, replacement
identity, selection checks, and approval rationale are not projected or
evaluated. The renderer loads no pattern source content.

`repository_evidence` is an array with one object per existing repository
evidence item in source order. Every object has exactly these keys in this
order:

```text
section_order, candidate_identity, path, inclusion_reason, line_range, content
```

`candidate_identity` is an object with exactly `source` and `value`, in that
order. `line_range` is an object with exactly `start_line` and `end_line`, in
that order. Each boundary is its source integer when present and JSON `null`
when absent. Empty content remains the empty JSON string. Lexical, input,
representation, and excerpt orders; line counts; estimator identity; token
estimates; capacities; totals; and remaining-capacity values are not projected.
They retain their narrower existing meanings in the preserved aggregate and
are not JSON full-packet accounting.

`warnings` is an array with one object per existing warning item in source
order. Every object has exactly these keys in this order:

```text
section_order, candidate_identity, path, exclusion_reasons
```

`candidate_identity` has the same exact shape as repository evidence.
`exclusion_reasons` is an array retaining source order. Every reason is an
object with exactly `code`, `values`, and `detail`, in that order; `values` is
an array retaining source order. Other provenance and evidence-order fields
remain reachable through the preserved aggregate.

`output_contract` is an object with exactly these keys in this order:

```text
required_response_elements, prohibitions
```

Each value is an array of the corresponding source directive identity strings
in existing canonical order. The JSON renderer adds no prose and infers,
omits, duplicates, or reorders no directive.

All enum-like values are projected as their exact accepted string values. All
strict integers are projected as JSON integers in canonical base-10 form.
Optional values named above are always present and use JSON `null` when absent.
Every collection named above is always present and uses `[]` or `{}` when
empty; no empty collection is replaced by `null` or omitted. No unlisted field
is present. Source strings are not trimmed, normalized, case-folded, or
line-ending-normalized.

### Deterministic JSON text

The projection is serialized under the exact semantics of:

```python
text = json.dumps(
    projection,
    ensure_ascii=True,
    allow_nan=False,
    sort_keys=False,
    separators=(",", ":"),
)
text += "\n"
```

The prescribed insertion orders above are therefore representation semantics;
`sort_keys=False` does not delegate order to incidental domain-model field
order. The text contains no insignificant spaces, tabs, or line breaks and ends
with exactly one LF (`U+000A`). A source newline is a JSON string escape and is
not a renderer-owned physical line break.

`ensure_ascii=True` is part of version 1: quotation marks, reverse solidus,
control characters, non-ASCII code points, and unpaired surrogate code points
receive the deterministic JSON escapes produced by that contract. Solidus is
not escaped. This makes the complete representation deterministic and
ASCII-safe while the boundary remains a Unicode Python `str`.
`allow_nan=False` is explicit even though the accepted projection contains no
floating-point value. The renderer emits no bytes, performs no character
encoding, prepends no BOM, and selects no charset or transport framing.

### Dispatch, validation, and failure boundary

The renderer performs exactly one ordered dispatch:

1. return an existing `RepositoryCandidateRetrievalFailure` unchanged by
   identity
2. return an existing `RepositoryContextInputLoadingFailure` unchanged by
   identity
3. return an existing `RepositoryContextTokenEstimationFailure` unchanged by
   identity
4. project one successful `AggregatedContextSections` exactly once

An upstream failure is not traversed, validated as an aggregate, wrapped,
translated, logged, inspected for recovery, or supplied to any collaborator.
The successful path has no collaborator and introduces no renderer-specific
failure. It is total for every valid successful aggregate, including empty
section collections, empty repository content, arbitrary accepted string
contents, and unpaired surrogates.

The request and result models are closed and reject unknown fields. Result
validation is deterministic in this order:

1. require an existing exact `AggregatedContextSections` instance as source
2. require `CANONICAL_CONTEXT_JSON_RENDERER_V1`
3. require the exact `application/json` media type
4. require `text` to equal the exact version 1 projection of that source

Invalid request or result construction is a contract-validation exception,
not a member of `ContextJsonRenderingResult`. Unexpected programmer exceptions
are not caught, translated, retried, or converted into an upstream or
Markdown failure. One invocation has no loop, fallback, alternative
representation, or recovery branch.

### Independent and deferred accounting

Version 1 defines rendering only. It selects no JSON accounting identity,
request, result, estimator port, tokenizer, maximum traversal, budget outcome,
validation order, exception policy, or response to a future over-budget JSON
result. It performs no estimate and claims no JSON token cost or budget fit.

Any future JSON full-packet accounting contract must consume the exact
`RenderedContextJson`, retain that exact object and its exact
`source_context_sections`, and obtain its own representation-specific evidence.
The shape and behavior of that future accounting interface require a separate
accepted decision before implementation.

ADR-0009 remains unchanged: Markdown accounting still preserves its exact
Markdown source chain, validates estimator responses in its accepted order,
calls the Markdown estimator exactly once after successful Markdown rendering,
derives the maximum through the accepted source traversal, and produces
successful immutable `within_budget` or `exceeds_budget` evidence. Existing
upstream failures still bypass Markdown estimation. No JSON invocation calls,
reuses, or alters that accountant or estimator.

ADR-0013 also remains unchanged. `ContextMarkdownBudgetExceededFailure` stays
terminal and fail-closed, and its `source_accounting` remains the exact
successful immutable ADR-0009 `exceeds_budget` object by identity. It is not a
JSON fallback request, does not cause this renderer to run, and grants no
authority to create another attempt or representation.

### Excluded scope

This decision defines and accepts the complete observable JSON renderer
interface but does not implement it. It grants or implements no truncation,
omission, reallocation, re-rendering, re-estimation, retry, mutation, recovery,
persistence, byte encoding, tokenizer-artifact provisioning, runtime wiring,
CLI or configuration behavior, JSON accounting, model invocation, validity
evaluation, pattern source loading, or shared Markdown/JSON implementation.

The separate pre-aggregation `SerializedContext` → `ContextExplanation` →
`StoredContextPacket` version 1 lineage remains unchanged and disconnected.
Existing `TaskSession` ownership, cardinality, identity, lookup, persistence,
and replacement decisions remain scoped only to that lineage. No rendered JSON
is a stored packet or receives persistence identity or ownership here.

No domain model, application module, implementation helper, test, dependency,
fixture, runtime composition, or CLI registration is added in this slice. The
smallest following slice may implement and test this exact interface directly
at the application seam.

## Consequences

Positive:

- JSON has one exact independently versioned text representation over the
  direct aggregate source
- exact aggregate and upstream-failure identity continuity remain observable
- compact deterministic escaping and ordering give future accounting one exact
  complete representation to measure
- internal planners, historical evidence, and narrower token values do not
  leak into the machine-facing payload
- Markdown rendering, accounting, and terminal failure behavior remain closed
  and unchanged

Negative:

- metadata intentionally omitted from version 1 JSON remains accessible only
  through `source_context_sections`
- ASCII escaping makes non-ASCII source text less readable in the raw JSON
- no JSON output exists until the separately authorized implementation slice
- no JSON budget evidence exists until a later accounting interface is accepted
