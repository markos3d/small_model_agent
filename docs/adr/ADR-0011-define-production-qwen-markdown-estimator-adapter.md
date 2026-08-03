# ADR-0011 — Define the Production Qwen Markdown Estimator Adapter

## Status

Accepted for the production Markdown token-estimator adapter contract.
Implementation and runtime wiring remain unresolved.

## Context

ADR-0005 through ADR-0010 remain authoritative. In particular, ADR-0008
defines `RenderedContextMarkdown` as the exact Unicode Markdown projection,
ADR-0009 defines `ContextMarkdownTokenEstimatorPort` and the complete
full-packet accounting behavior around it, and ADR-0010 selects a production
adapter for that port as the next Phase 4 direction.

The repository's first target environment names Qwen 27B served through vLLM.
`Qwen/Qwen3.5-27B` now supplies one concrete target-model tokenizer artifact.
Its published `tokenizer.json` has SHA-256
`5f9e4d4901a92b997e463c1f46055088b6cca5ca61a6522d1b9f64c4bb81cb42`.
Hugging Face `tokenizers` can construct a tokenizer directly from local JSON
bytes and encode one raw text value without adding special tokens.

Three adapter designs were compared:

1. A fixed Qwen adapter with one pinned artifact, dependency, identity, and
   counting algorithm.
2. A generic content-addressed adapter whose runtime profile selects an
   artifact, model association, dependency version, and derived identity.
3. A dependency-free Unicode-code-point estimator with no tokenizer artifact.

The fixed adapter gives the strongest module depth for the current target: the
existing port stays small while artifact integrity, tokenizer construction,
Unicode behavior, caching, and failures remain local to one implementation.
The generic design places more configuration and identity machinery at the
composition seam than one selected production target requires. The code-point
design is simpler but has no reliable relationship to Qwen token-window usage;
it could both waste available context and report a false fit.

Putting tokenizer calls inside the accountant was also rejected. It would
erase the accepted estimator seam, couple application accounting to one
infrastructure dependency, and spread target-model knowledge into the caller.
A separate public tokenizer-loader port was rejected as a hypothetical,
shallow seam: only this production loader requires it. Private helpers remain
permitted inside the adapter implementation.

## Decision

### Adapter, identity, and seam

The production adapter is `Qwen35ContextMarkdownTokenEstimator`. It directly
satisfies the existing, unchanged `ContextMarkdownTokenEstimatorPort` at the
application seam. Its supported immutable identity constant is:

```python
QWEN35_27B_CONTEXT_MARKDOWN_TOKEN_ESTIMATOR_V1 = ContextMarkdownTokenEstimatorIdentity(
    name="qwen35_27b_context_markdown_tokenizer",
    version=1,
)
```

Version 1 names the complete contract in this ADR: target-model relationship,
artifact digest, dependency version, initialization, Unicode handling,
tokenizer invocation flags, token-count algorithm, caching, and failure behavior. Any
change to a count-affecting part of that contract requires a different identity
or version.

The adapter belongs in `smc.adapters`, separate from the repository-input
estimator. It does not reuse, wrap, re-export, promote, or share the
repository-input estimator's algorithm or identity.

After successful construction, the port's `identity` property returns the
supported constant without filesystem, cache, environment, tokenizer, or
network access. Its `estimate` method has exactly the existing request and
result types; no tokenizer-specific field is added to the application seam.

### Algorithm and target-model relationship

For one `ContextMarkdownTokenEstimateRequest`, the adapter performs exactly:

```python
source = request.source_rendered_context
encoding = tokenizer.encode(source.text, add_special_tokens=False)
estimated_tokens = len(encoding.ids)
```

There is one tokenizer encode call for the complete exact
`RenderedContextMarkdown.text`. The adapter does not split the text, traverse
sections, estimate repository inputs, sum prior estimates or allocations,
render again, retry, truncate, pad, or batch.

The tokenizer is the `tokenizer.json` published for
`Qwen/Qwen3.5-27B`, identified by the exact SHA-256 above. The estimate is
therefore the target tokenizer's count for the standalone Markdown text. It is
not a complete vLLM or chat-completions request count: version 1 adds no chat
template, role wrapper, generation prompt, BOS, EOS, or other automatically
inserted special token. Those possible future prompt-envelope costs are not
part of `RenderedContextMarkdown` or ADR-0009 full-packet Markdown accounting.
The adapter claims no compatibility with another Qwen model, a floating model
revision, or a deployment whose tokenizer artifact has a different digest.

### Dependency and local artifact configuration

The direct production dependency is exactly `tokenizers==0.23.1`. The exact
version must appear in project dependency metadata and the resolved lock when
the adapter is implemented. `transformers`, `AutoTokenizer`, Hub clients,
remote code, and model invocation are not used.

The adapter constructor accepts exactly one configuration value: an absolute
local `pathlib.Path` to `tokenizer.json`. The path is only a deployment locator;
it does not vary the accepted tokenizer semantics. The file must be a readable
regular file whose raw bytes have the accepted SHA-256. No model name,
revision, endpoint, access token, cache directory, fallback path, download
flag, tokenizer option, or expected digest is caller-configurable.

The composition root must supply the artifact path explicitly. This decision
does not add a CLI option or configuration-file field; those are runtime-wiring
decisions. The adapter never searches the working directory, user cache,
environment, installed model directories, or network.

Artifact bytes are local adapter configuration only. Reading and hashing them
does not encode the Markdown and introduces no context-packet byte interface or
evidence.

### Initialization and caching

Initialization is eager, synchronous, and fail-fast. Construction performs
these operations in order:

1. require an absolute path to a readable regular file
2. read the artifact bytes exactly once
3. verify their SHA-256
4. construct one `tokenizers.Tokenizer` from those same verified bytes
5. disable truncation and padding

No partially initialized adapter is returned. The adapter retains that one
tokenizer instance for its own lifetime and reuses it across estimates. It has
no process-global, thread-local, filesystem, model-Hub, text, token-list, or
result cache; performs no lazy initialization, artifact refresh, mtime polling,
or cache invalidation; and does not mutate the tokenizer after construction.
The composition root owns adapter lifetime.

### Unicode and exact evidence continuity

The adapter passes the exact Python `str` value from
`source_rendered_context.text` directly to the one tokenizer encode call. It
does not normalize, strip, case-fold, repair, escape, replace, concatenate,
encode and decode, change line endings, remove a BOM, or otherwise create a
modified Markdown value. The pinned artifact's intrinsic NFC normalization is
part of the identified Qwen tokenizer algorithm only; it does not replace or
mutate the rendered text or source evidence.

All well-formed Unicode scalar values, including embedded NUL, combining
characters, variation selectors, and zero-width joiners, are ordinary input to
the pinned tokenizer. A Python string containing an unpaired surrogate is not
silently repaired or replacement-encoded and produces the estimation exception
defined below.

On success the adapter returns exactly one `ContextMarkdownTokenEstimate` with:

- `estimator_identity` equal to its supported identity
- `source_rendered_context` set to the exact
  `request.source_rendered_context` object by identity
- `estimated_tokens` set to the strict non-negative integer token count

It never reconstructs `RenderedContextMarkdown`, mutates it or its text, or
returns `None`, a boolean, a negative value, or disconnected evidence.

### Exceptions and failures

Initialization failures raise one adapter-owned
`Qwen35ContextMarkdownTokenEstimatorInitializationError`. Its closed reason is
the first applicable value in this order:

1. `invalid_artifact_path`
2. `artifact_unavailable`
3. `artifact_digest_mismatch`
4. `artifact_invalid`

An unpaired surrogate raises the adapter-owned
`Qwen35ContextMarkdownTokenEstimationError` with reason
`unsupported_unicode_scalar`. Any other exception from the one tokenizer call
is chained into that same exception type with reason
`tokenizer_execution_failed`. The adapter does not retry, fall back, return a
partial or missing estimate, invoke another tokenizer, or translate an
exception into accounting evidence.

These exceptions remain outside ADR-0009's closed
`ContextMarkdownTokenAccountingResult`. The accountant does not catch,
translate, or retry them. ADR-0009's five invalid-response outcomes and their
validation order remain exactly unchanged.

### Deterministic and offline guarantees

For the same exact well-formed Unicode text, verified artifact bytes,
`tokenizers==0.23.1`, and supported Python runtime, the adapter returns the same
integer independently of locale, time, environment, current directory, Hub
state, or network availability. Construction and estimation make no network
request. A missing, unreadable, changed, or invalid artifact fails explicitly
instead of downloading, upgrading, searching, or substituting another
algorithm. The vocabulary is not modified and the algorithm uses no randomness.

### Exact accounting and lineage preservation

This decision changes no application or domain interface. For a successful
rendering, `DeterministicContextMarkdownTokenAccountant` still reads the
adapter identity and calls `estimate` exactly once. Existing
`RepositoryCandidateRetrievalFailure`, `RepositoryContextInputLoadingFailure`,
and `RepositoryContextTokenEstimationFailure` outcomes still bypass even the
adapter identity and pass through unchanged by object identity.

The accountant still validates estimator identity, rendered-context evidence,
missing estimate, invalid estimate, and negative estimate in that exact order.
It still derives the maximum from the preserved source chain and produces the
same `within_budget` or `exceeds_budget` evidence. `exceeds_budget` remains a
successful immutable outcome and grants no authority to truncate, omit,
reallocate, re-render, retry, mutate, persist, or select another representation.

This adapter introduces no Markdown encoding or packet-byte semantics. JSON
remains an independent future renderer with its own representation-specific
accounting; this Markdown estimate is not JSON budget evidence.

The separate `SerializedContext` → `ContextExplanation` →
`StoredContextPacket` version 1 lineage remains pre-aggregation and unchanged.
Its accepted `TaskSession` ownership, one-replaceable-packet cardinality,
identity, lookup, and persistence constraints remain scoped only to that
stored-packet contract. This decision connects no rendered Markdown or token
estimate to that lineage.

### Scope of this decision

This decision accepts the complete observable production adapter contract but
adds no adapter implementation, dependency, tokenizer artifact, test, runtime
wiring, CLI behavior, configuration schema, over-budget policy, JSON behavior,
persistence, explanation integration, or model invocation. The smallest next
slice may implement and test this adapter directly through the existing port.

## Consequences

Positive:

- production Markdown accounting gains a target-tokenizer-exact adapter design
  without enlarging or moving the existing application seam
- tokenizer selection, integrity, initialization, caching, Unicode behavior,
  and failures remain local to one deep adapter module
- one readable estimator identity denotes one complete, reproducible contract
- runtime estimation is deterministic and offline after explicit local
  artifact provisioning
- accounting, upstream failure ordering, over-budget semantics, JSON
  independence, and stored-packet lineage remain unchanged

Negative:

- deployment must provision the exact 12.8 MB tokenizer artifact locally
- the exact tokenizer dependency increases installation size and platform
  compatibility obligations
- changing the target tokenizer, artifact, dependency semantics, or tokenizer
  invocation flags requires a new estimator identity or version
- the estimate deliberately excludes future chat-template and prompt-envelope
  tokens
- initialization and tokenizer execution can raise adapter exceptions outside
  the closed accounting-result union

## References

- [Qwen/Qwen3.5-27B tokenizer artifact](https://huggingface.co/Qwen/Qwen3.5-27B/blob/main/tokenizer.json)
- [Hugging Face Tokenizer interface](https://huggingface.co/docs/tokenizers/main/api/tokenizer)
- [Hugging Face tokenizers 0.23.1 release](https://github.com/huggingface/tokenizers/releases/tag/v0.23.1)
