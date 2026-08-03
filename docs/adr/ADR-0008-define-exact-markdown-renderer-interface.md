# ADR-0008 — Define the Exact Markdown Renderer Interface

## Status

Accepted for the Markdown renderer interface. Renderer implementation and
Markdown full-packet accounting remain unresolved.

## Context

ADR-0005 makes `AggregatedContextSections` the terminal canonical structured
source for every future renderer. ADR-0006 requires an exact renderer to be
accepted and completed before representation-specific full-packet accounting
can be defined. ADR-0007 selects human-readable Markdown as the first renderer
interface to specify, but deliberately leaves every observable representation
rule unresolved.

The aggregate already supplies the exact seven serialized section objects in
canonical order and preserves one complete source chain. No additional
assembly decision is needed. The next unblocked slice is therefore to define a
single direct Markdown rendering interface precisely enough that its
implementation can be tested solely through that interface.

## Decision

### Interface and result

The first Markdown renderer is `canonical_context_markdown` version 1. The
closed immutable identity type is `ContextMarkdownRendererIdentity`, and its
supported constant is `CANONICAL_CONTEXT_MARKDOWN_RENDERER_V1`. The
`DeterministicContextMarkdownRenderer.render` interface accepts one closed,
immutable `RenderContextMarkdownRequest` whose only field,
`context_sections_result`, is one existing `ContextSectionsAggregationResult`.
It has these outcomes:

- a successful `AggregatedContextSections` produces one immutable, closed
  `RenderedContextMarkdown`
- an existing `RepositoryCandidateRetrievalFailure`,
  `RepositoryContextInputLoadingFailure`, or
  `RepositoryContextTokenEstimationFailure` is returned unchanged by identity

The return union is named `ContextMarkdownRenderingResult` and contains exactly
those four possible result types.

`RenderedContextMarkdown` contains only:

- `source_context_sections`: the exact successful `AggregatedContextSections`
  object supplied to the renderer
- `renderer_identity`: `canonical_context_markdown` version 1
- `media_type`: the exact string `text/markdown`
- `text`: the complete rendered Unicode Python `str`

The renderer is a text interface. It emits no bytes and performs no encoding.
Any future byte encoding is a separate consumer decision and is not part of
version 1. The text uses LF (`U+000A`) for every renderer-owned line ending,
has no renderer-prepended BOM, begins with `# Task`, and ends with exactly one
LF.

The renderer is total for every valid successful aggregate and introduces no
renderer-specific failure. Closed validation of the request and result rejects
unknown fields, unsupported identities, media types other than
`text/markdown`, a source other than the exact aggregate, or text that is not
the exact version 1 projection of that source.

### Literal blocks and escaping

All source strings that are not closed symbolic identifiers are emitted by one
literal-block rule. This prevents source text from becoming Markdown structure
and avoids field-specific escaping behavior.

For a source string, first replace every CRLF and every remaining CR with LF.
Let `n` be the greater of three and one more than the longest consecutive run
of backticks in the normalized value. Its literal block is:

1. `n` backticks followed by `text` and LF
2. the normalized value unchanged
3. one LF if the normalized value does not already end in LF
4. `n` backticks

An empty string therefore produces one empty line between the opening and
closing fences. A labeled literal is the exact label followed by `:`, two LFs,
and the literal block. The dynamic fence is the only Markdown escaping rule;
no entity, backslash, tab, or other character escaping is performed.

Closed enum values, validated identifiers, integers, supported pattern-version
constraints, and the exact word `none` are emitted inside single-backtick code
spans. Formally, `inline(x)` is one backtick, the source value `x`, and one
backtick. Existing validation precludes an embedded backtick in each value used
this way. Tuple items retain source order. Pattern stack entries retain the
already canonical mapping order. No source collection is re-sorted by the
renderer.

### Document framing and separators

The renderer emits these level-one headings in this exact order and spelling:

1. `# Task`
2. `# Task Classification`
3. `# Mandatory Rules`
4. `# Architecture Constraints`
5. `# Approved Patterns`
6. `# Relevant Repository Evidence`
7. `# Excluded or Dangerous Examples`
8. `# Output Contract`

`Task Classification` is a second heading emitted from the canonical `task`
section; it does not create an eighth section identity or allocation.

Every heading, paragraph, complete consecutive list, subheading, and labeled
literal described below is a fragment with no trailing LF. An unlabeled
literal block is also a fragment; the literal block inside a labeled literal is
not joined separately. Fragments are joined by exactly two LFs, and one final
LF is appended to the complete document. There are no leading spaces, trailing
spaces, tabs, HTML, comments, or thematic breaks introduced by the renderer.

### Task projection

`# Task` is followed by the task text as one unlabeled literal block.

`# Task Classification` is followed by exactly these bullets:

```markdown
- Stack: `<stack>`
- Intent: `<intent>`
- Artifact target: `<artifact_target>`
- Feature module: `<feature_module-or-none>`
- Risk: `<risk>`
```

Angle-bracket placeholders above denote the corresponding source value, not
literal angle-bracket text. Classification reasons are not rendered in version
1; they remain available through `source_context_sections`.

### Mandatory-rules and architecture projections

Each mandatory-rule item emits `## Rule <section_order>` followed by these
bullets in order:

```markdown
- ID: `<id>`
- Kind: `<kind>`
- Priority: `<priority>`
- Status: `<status>`
- Origin: `<origin>`
```

It then emits labeled literals `Source` and `Content`, in that order.

Each architecture item emits `## Constraint <section_order>`, the same five
bullets, and the same `Source` and `Content` labeled literals. Scope, tags, and
validity dates are not rendered in version 1 and remain in the preserved
source. No validity date is evaluated or described.

If either section has no items, its heading is followed by the exact italic
paragraph `_None._`.

### Approved-pattern projection

Each approved-pattern item emits `## Pattern <section_order>` followed by:

1. these exact bullets, with each placeholder replaced by `inline` of its
   source value:

   ```markdown
   - ID: `<id>`
   - Status: `<status>`
   - Quality: `<quality>`
   ```

2. the labeled literal `Name`
3. `### Intents`, then one bullet consisting of `- ` followed by
   `inline(intent)` per intent
4. `### Stack`, then one bullet consisting of `- `, `inline(name)`, `: `, and
   `inline(constraint)` per stack entry
5. the labeled literals `Provenance repository` and `Provenance commit`
6. `### Allowed Copy`, `### Prohibited Copy`, and `### Constraints`, each
   followed by one bullet consisting of `- ` and `inline(value)` per
   corresponding source value
7. the labeled literal `Metadata path`
8. `### Source Paths`, followed by one numbered labeled literal named
   `Source path <one-based-position>` for each path, or `_None._` when empty

Pattern status is the only rendered approval evidence. The renderer adds no
approval rationale and loads no pattern source content. Validity dates and
replacement identity are not rendered and are not evaluated. An empty patterns
section emits `_None._`.

### Repository-evidence projection

Each repository-evidence item emits
`## Repository Evidence <section_order>` followed by:

1. `Candidate source: ` followed by `inline(candidate_identity.source)`
2. the labeled literal `Candidate value`
3. the labeled literal `Path`
4. `Inclusion reason: ` followed by `inline(inclusion_reason)`
5. `Lines: ` followed by `inline("none")` when `start_line` and `end_line`
   are absent, otherwise `inline("<start_line>-<end_line>")` after replacing
   both placeholders with their decimal integer values
6. the labeled literal `Content`, including the defined empty literal block
   when the source content is empty

No estimate, allocation, capacity, or remaining-capacity value is rendered.
Those values retain their existing narrower meanings in the preserved source.
An empty repository-evidence section emits `_None._`.

### Warnings projection

Each warning emits `## Warning <section_order>`, then `Candidate source: `
followed by `inline(candidate_identity.source)`, and then the labeled literals
`Candidate value` and `Path`. Each exclusion reason, in source order, emits
`### Reason <one-based-position>`, followed by:

1. `Code: ` followed by `inline(code)`
2. `### Values`, then one numbered labeled literal named
   `Value <one-based-position>` for every value
3. the labeled literal `Detail`

The renderer adds no warning rationale or fallback prose. Other provenance
fields remain available only through `source_context_sections`. An empty
warnings section emits `_None._`.

### Output-contract projection

The output-contract section emits `## Return` followed by this exact ordered
list, one entry for each existing required directive in canonical order:

```markdown
1. Concise task interpretation.
2. Files that should change.
3. Implementation plan.
4. Risks and unknowns.
```

It then emits `## Prohibitions` followed by these exact bullets, one for each
existing prohibition in canonical order:

```markdown
- Do not write code.
- Do not call tools not listed by the runtime.
```

No directive is inferred, omitted, duplicated, or reordered.

### Scope of this decision

This decision accepts the complete observable Markdown renderer interface but
does not implement it. The smallest following slice may implement and test this
interface directly. Markdown full-packet accounting remains blocked until that
implementation is complete.

JSON remains a separate future renderer. It is not derived from this Markdown
projection, need not share its implementation or output model, and cannot use
future Markdown accounting as JSON budget evidence.

This decision adds no packet bytes, token estimation or budgeting, over-budget
behavior, persistence, ownership, validity-date behavior, pattern source
loading, approval rationale, hidden fallback, inferred identity or version,
model semantics, explanation integration, or CLI behavior. The existing
`SerializedContext` → `ContextExplanation` → `StoredContextPacket` version 1
lineage and its `TaskSession` decisions remain separate and unchanged.

## Consequences

Positive:

- the Markdown implementation now has one complete, testable interface
- arbitrary source text cannot alter the surrounding Markdown structure
- output text is deterministic without introducing a byte contract
- exact aggregate continuity and upstream failure identity remain observable
- narrower token evidence cannot be mistaken for complete Markdown accounting

Negative:

- the representation is deliberately verbose because arbitrary text is fenced
- classification reasons and some preserved metadata are not visible in
  version 1 Markdown
- no rendered output or full-packet budget evidence exists until later slices
- any future byte consumer must make and accept its own encoding decision
