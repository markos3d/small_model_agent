# ADR-0020 — Canonical User-Prompt-Only Trace-Set JSON Representation

## Status

Accepted for Phase 5 version 1 trace-set serialization and decoding.

## Decision

One complete version 1 `UserPromptOnlyTraceSet` has exactly one canonical,
versioned, deterministic JSON byte representation identified as
`canonical_user_prompt_only_trace_set_json` version 1. The document is compact
UTF-8 JSON with ASCII escaping, exact declared field order, canonical nested
collection order, `","`/`":"` separators, and exactly one terminal LF.

The document serializes only newly observed trace evidence. The shared
`BenchmarkSuite` is embedded exactly once as its existing
`canonical_benchmark_suite_json` version 1 value. Each task entry follows the
canonical suite task order and carries only its stable task ID, the loader's
absolute source path, the closed boundary-crossing invocation outcome with its
exact output text or sanitized failure reason, and the four runtime-observation
evidence unions. Every other value in the preserved source chain — loader,
decoder, preparation, run-specification, and set identities, the size limit,
the `user_prompt_only` baseline, the immutable
`unsloth/Qwen3.8-27B-NVFP4` revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` runner configuration, the absent
system prompt, and the single exact user message — is fixed by the closed
version 1 contracts and is not repeated in the document.

Decoding re-establishes exact object-identity links by construction: it builds
one `BenchmarkSuite` and one benchmark-suite decoding success, then rebuilds
every per-task chain around those same objects and the suite's own task
objects, binds each reconstructed attempt to its observation and trace, and
assembles the attempt set, observation set, and trace set from those identical
instances. The reconstructed set must satisfy the existing canonical
validators, and its re-serialization must reproduce the input bytes exactly;
semantically equivalent noncanonical documents are rejected with the canonical
replacement bytes as evidence.

Serialization fails closed with sanitized `noncanonical_trace_set` evidence for
input that no longer satisfies `validate_canonical_user_prompt_only_trace_set`.
Decoding returns closed sanitized failure evidence — BOM, malformed UTF-8,
malformed JSON, duplicate object key, unsupported document identity, schema
validation failure, or noncanonical document — without exception text.

## Consequences

Serialize-then-decode yields an equal canonical trace set whose internal links
pass the identity validators, and decode-then-serialize reproduces the exact
canonical bytes, so byte equality is trace-set equality. Documents produced on
one host embed that host's absolute source path and remain evidence of that
execution environment. A future contract version, not this document, must
represent any evidence the version 1 validators currently fix. No filesystem,
storage, model, network, or CLI behavior is introduced.
