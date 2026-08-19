# ADR-0044 — SMC Context Baseline Lineage

## Status

Accepted for the Phase 5 `smc_context_packet` baseline. This decision fixes the
exact Phase 4 source representation, context-construction authority, task and
repository continuity, prompt placement, persistence ownership, failure
closure, and compatibility boundary. It does not execute a model or alter any
existing Phase 4 or `user_prompt_only` contract.

## Context

The informal baseline name says “SMC context packet”, but Phase 4 has two
deliberately disconnected lineages. `StoredContextPacket` version 1 wraps the
pre-aggregation `ContextExplanation` and has session-oriented storage intent;
it is not rendered model input. The independently rendered
`canonical_context_json` version 1 contains the complete ordered context
sections, and its accounting chain proves the exact text against the accepted
context maximum. Prior ADRs prohibit treating rendered JSON as the existing
stored packet or silently connecting their identities.

The JSON use case also requires explicit task intents, project stack versions,
candidate and token limits, optional known feature modules, configured
knowledge and pattern inventories, a completed repository scan, repository
content, and the accepted JSON estimator artifact. Those choices must be
reproducible for a benchmark and cannot be inferred from expected evidence.

## Decision

### Exact model-input representation

The authoritative baseline-D context is exactly the
`RenderedContextJson.text` retained by one successful, within-budget
`ContextJsonTokenAccounting` returned by the existing Phase 4 JSON production
use case. Its renderer remains `canonical_context_json` version 1, media type
remains `application/json`, estimator identity and exact token count remain in
the accounting evidence, and every aggregated section and nested source object
remains unchanged.

`StoredContextPacket` version 1, `ContextExplanation`, serialized pre-
aggregation context, Markdown rendering, JSON rebuilt from parsed values,
section-only text, and over-budget or failed JSON results are not valid
baseline inputs. The public baseline identity remains the already documented
`smc_context_packet`; “packet” is the experiment label, not authority to reuse
the disconnected stored-packet contract.

### Construction authority and plan

One external `canonical_smc_context_baseline_plan` version 1 JSON document
records the reproducible caller-owned inputs not present in the suite. It names
exactly one existing `suite_id` and contains one entry per suite task in
canonical suite order. Each entry contains the exact `task_id`, exact
`repository_version`, non-empty ordered unique `task_intents`, ordered unique
`project_stack_versions` name/value pairs, ordered unique
`known_feature_modules` (which may be empty), a strict positive
`maximum_included_candidates`, a strict positive `maximum_tokens`, and a
non-negative `model_output_reserve_tokens` smaller than `maximum_tokens`.

The plan does not contain paths, tokenizer identity, knowledge or pattern
content, expected evidence, selected artifact paths, or a rendered context.
It uses strict fields, compact ASCII JSON and one terminal LF. Its explicit-
path stable regular-file loader is bounded to 1 MiB and preserves exact bytes
and decoder evidence. The plan's source path and the separately supplied
tokenizer path are operational inputs only and never canonical or CLI failure
evidence.

For each task the composition root requires an already materialized repository
whose observed 40-lowercase-hex `HEAD` equals the task and plan revision, and a
completed scan whose repository and Git revision evidence matches that same
checkout. It loads knowledge and patterns through existing configured sources,
repository contents through the existing confined reader, and the JSON token
estimator through its existing explicit tokenizer artifact. It calls the
existing JSON use case with the exact task prompt and exact plan entry. It does
not check out, fetch, analyze, repair, mutate, infer parameters, or consult
benchmark expected evidence.

The additive preparation identity is
`canonical_smc_context_baseline_input_preparation` version 1. Success retains
by object identity the complete successful benchmark task preparation, plan
loader and decoded-plan chain, selected plan entry, repository/scan continuity
evidence, and exact successful Phase 4 `ContextJsonTokenAccounting`. Its
baseline system input is the unchanged rendered JSON text; no copying or
re-rendering establishes evidence.

### Prompt placement and checkpoint

The future run specification uses exactly the immutable
`unsloth/Qwen3.8-27B-NVFP4` weights at Hugging Face Git revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` and the existing deterministic
generation settings. It contains exactly:

1. one `system` message containing the unchanged
   `RenderedContextJson.text`; and
2. one `user` message containing the unchanged `BenchmarkTask.prompt`.

The task intentionally appears both in the canonical JSON task section and as
the user request. Removing it from the renderer would create a new Phase 4
representation; omitting the user message would make baseline D's chat
placement incomparable with baselines B and C. No labels, separators, prompt
rewrites, or expected evidence are added.

The existing Qwen3.5 JSON estimator identity remains honest accounting
evidence and is not relabeled as Qwen3.8. The OpenAI-compatible endpoint still
cannot prove the pinned weights revision. A later estimator migration requires
its own accepted identity and must not rewrite older context evidence.

### Persistence ownership

No pre-invocation context store is required. The accepted JSON accounting
object is transient until the invocation attempt, after which the eventual
additive `smc_context_packet` task trace stores the complete preparation,
rendering, accounting, invocation, and runtime lineage immutably and atomically
under its run/task identity. A failed boundary-crossing invocation retains the
same exact context lineage. A process that ends before trace creation has no
completed run, matching the existing suite-run semantics.

The new trace must use a new canonical document and additive persistence table;
it must not enter `canonical_user_prompt_only_trace_set` version 1, the existing
schema-version-3 user-prompt-only document table, `StoredContextPacket`, or a
session lookup. A later persistence ADR may allocate schema version 4 for the
additive tables while keeping all version 1 documents and decoders closed.

### Failure closure and precedence

Existing suite-load, decoder, and task-preparation failures pass through
unchanged. Another successful baseline fails as
`unsupported_baseline_identity` before plan or repository access. Plan
load/decode failure precedes suite reconciliation; missing, duplicate, or
mismatched task/revision/parameter evidence precedes repository inspection;
repository `HEAD` and completed-scan mismatch precede inventory and content
loading. Existing Phase 3 and Phase 4 failures then pass through unchanged by
identity in their established order. An over-budget JSON response remains its
existing terminal failure and is never truncated, retried, or replaced.
Inconsistent final preparation evidence is last.

No partial input exists. Terminal output may name only closed contract,
outcome, reason, run/task identifiers already permitted, and safe fixed bounds
or counts. It emits no paths, repository evidence, adapter evidence, exception,
host detail, prompt, context text, model output, tokenizer path, or rejected
identifier.

### Composition, CLI, and compatibility

A later additive multi-baseline run command may require `--smc-plan` and
`--tokenizer` only for `smc_context_packet`. YAML schema version 1 gains no
benchmark-plan or tokenizer-path state. Existing `smc context`, `smc benchmark
run`, `smc init`, and `smc doctor` behavior and outputs remain unchanged. Exit
codes 1–14 remain fixed; later baseline-run failures reuse the existing
benchmark run command-family exit code while machine-readable output names the
closed reason.

All existing configuration, Phase 4 identities, benchmark SQLite schema
version 3, `user_prompt_only` traces and sheets, scorer provenance,
authentication, registry initialization, and legacy unattributed submissions
remain byte- and semantics-unchanged until separately accepted additive
implementation decisions.

## Consequences

Baseline D measures the exact production Phase 4 JSON representation rather
than a similarly named but structurally different stored object. Its complete
input can be audited from immutable trace evidence, while unsafe, unavailable,
mismatched, or over-budget context closes the baseline instead of degrading it.
The benchmark requires an explicit context plan, pinned checkout, matching
completed scan, configured inventories, and provisioned tokenizer artifact
before model execution can be authorized.

This decision adds no model execution, network access, repository mutation,
automatic scan, hidden migration, fallback, retry, truncation, credential
behavior, scorer lifecycle, timestamp, retention, threshold, grade, ranking,
or immutable-evidence replacement.
