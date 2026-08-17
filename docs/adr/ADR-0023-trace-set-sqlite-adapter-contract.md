# ADR-0023 — Trace-Set SQLite Adapter Contract

## Status

Accepted for the Phase 5 version 1 trace-set SQLite adapter contract only.
The adapter implementation, database file location and name, configuration,
initializer and CLI wiring, packaging force-includes, diagnostics, timestamps,
lifecycle, retention, report, and CLI behavior remain unresolved.

## Context

ADR-0021 fixes the production persistence mechanism — a SQLite document store
whose authoritative stored value is the exact
`canonical_user_prompt_only_trace_set_json` version 1 bytes, with byte
equality as the idempotent-create and `already_exists` judgment and every
lookup re-validated through the existing fail-closed decoder — and ADR-0022
fixes its schema: the two-column `user_prompt_only_trace_sets` table in the
separately versioned benchmark trace database. Both defer one joint: the
exact port-level mechanics by which an undecodable or run-ID-mismatched
stored document crosses the unchanged seam as closed
`invalid_stored_evidence` rather than `storage_unavailable`.

The seam today is narrow by design. The port exposes only
`create(run_id, trace_set) -> UserPromptOnlyTraceSet | None` and
`get(run_id) -> UserPromptOnlyTraceSet | None`. The coordinator owns
canonical validation, the identity-based conflict judgment, the run-ID match
check on loaded objects, and sanitized closure: it maps every adapter
exception to `storage_unavailable` and discards all exception text. A loaded
object that fails canonical validation or disagrees with the requested run ID
already becomes `invalid_stored_evidence` — but stored bytes that cannot be
decoded into an object at all have no value the adapter can return, so today
they could only surface as a generic exception and be misreported as
`storage_unavailable`.

Four port mechanics were considered:

1. A single closed, argument-free marker exception declared on the seam,
   raised by the adapter and caught by the coordinator ahead of its generic
   exception handler.
2. Widening the port return type to a closed evidence union the adapter
   constructs itself.
3. Returning `None` for undecodable stored documents.
4. The coordinator classifying failures by inspecting exception content.

Widening the return type is rejected. It moves the sanitized-closure
judgment ADR-0019 assigns to the coordinator into every adapter, duplicates
the closed result vocabulary on the port surface, and widens a seam whose
narrowness is an accepted consequence of ADR-0021.

Returning `None` is rejected as fail-open. `None` is the seam's absence
signal; reusing it would report corrupted stored evidence as closed
`not_found` and make invalid evidence indistinguishable from an empty store.

Classifying by exception content is rejected. It requires exception text to
cross and be interpreted at the seam, which the sanitization discipline
forbids, and it makes the judgment depend on adapter-internal wording.

## Decision

The port module `smc.application.ports.user_prompt_only_trace_set_storage`
declares one closed marker exception,
`UserPromptOnlyTraceSetInvalidStoredEvidenceError`, subclassing `Exception`
directly and constructed with no arguments: it carries no message, run ID,
stored bytes, decoder evidence, or SQLite detail. Raising this type is the
seam's only channel for invalid stored evidence the adapter cannot express as
a returned object. The port method signatures are unchanged.

The coordinator's exception mapping gains exactly one typed case: in both
`store` and `get`, `UserPromptOnlyTraceSetInvalidStoredEvidenceError` is
caught ahead of the generic handler and becomes the closed
`invalid_stored_evidence` failure for the requested run ID; every other
adapter exception still becomes `storage_unavailable`. The closed result
unions, outcomes, reasons, and the coordinator's own post-lookup canonical
re-validation and run-ID match check remain unchanged as seam-owned defense.
This resolves the mechanics ADR-0021 deferred without reopening ADR-0019:
the marker is a seam-declared signal, not a generic adapter exception, and
generic adapter exceptions keep their `storage_unavailable` meaning.

The production adapter's obligations against that seam are fixed as:

- **Create serializes first.** `create` serializes the supplied trace set to
  its canonical version 1 bytes using the existing deterministic serializer.
  The coordinator has already validated the set, so a serialization failure
  is an invariant breach surfaced as an ordinary sanitized exception — it
  concerns supplied, not stored, evidence and never raises the marker.
- **Unique-key insert is the conflict detector.** `create` attempts a plain
  insert of `(run_id, canonical bytes)` into `user_prompt_only_trace_sets`;
  the primary key alone detects occupation. A fresh insert returns `None`.
- **Byte equality judges conflicts.** On an occupied run ID, `create` reads
  the stored bytes for that key. Byte-equal stored content is the idempotent
  case and returns the exact supplied object, preserving the coordinator's
  identity-based judgment. Byte-different stored content is decoded through
  the existing fail-closed decoder and the decoded stored set is returned, so
  the coordinator reports closed `already_exists` without replacement.
- **Every read of stored bytes is decode-validated.** `get` performs a
  single-row primary-key lookup; an absent row returns `None`. Present bytes
  — on lookup, and on conflict judgment during `create` — are passed through
  the existing fail-closed `canonical_user_prompt_only_trace_set_json_decoder`
  version 1. Undecodable stored bytes, and decoded sets whose `run_id`
  disagrees with the row key, raise the marker. A decoded set is returned
  exactly as the decoder reconstructed it, never repaired, re-encoded, or
  substituted.
- **Sanitized failure discipline.** The marker is always raised bare. The
  adapter never translates SQLite, filesystem, or other operational failures
  into the marker or into `None`; they propagate as ordinary exceptions whose
  text the coordinator discards. `None` means exactly fresh-insert success on
  `create` and absence on `get`.
- **Immutability at the statement level.** The adapter issues only inserts
  and single-row reads against `user_prompt_only_trace_sets`; no update,
  upsert, delete, rewrite, re-encoding, reformatting, or compression
  statement exists in the contract.

## Constraints

- The ADR-0019 seam semantics, the ADR-0021 mechanism obligations, and the
  ADR-0022 schema remain unchanged; this decision only fixes how they meet at
  the port.
- `canonical_user_prompt_only_trace_set_json` version 1 remains the single
  byte representation crossing storage; the adapter introduces no alternate
  serialization and stores no noncanonical bytes.
- The marker exception is the only seam-declared exception type; no further
  typed adapter exceptions join the contract without a new decision.
- The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity remains fixed
  inside the closed document contract and gains no adapter-level
  representation.
- This decision adds no code: the adapter implementation, the marker and
  coordinator-mapping code, database file location and name, configuration,
  initializer and CLI wiring, packaging force-includes, diagnostics,
  timestamps, lifecycle, retention, cleanup, retry, recovery, report, and CLI
  behavior remain future slices.

## Consequences

Positive:

- undecodable and run-ID-mismatched stored documents surface as closed
  `invalid_stored_evidence` through one explicit, text-free channel, never as
  `storage_unavailable`
- the port signature and result unions stay exactly as accepted; adapters
  never construct seam results or perform sanitized closure
- corrupted stored evidence is detected on every read path, including the
  conflict judgment inside `create`
- the adapter implementation slice is left purely mechanical: serialize,
  insert, compare, decode, and raise the one declared marker

Negative:

- the coordinator's exception handling must distinguish one typed case, a
  seam-side change the implementation slice must cover with tests
- conflict judgment on `create` requires reading and possibly decoding the
  complete stored document
- a stored document that is byte-different and undecodable reports
  `invalid_stored_evidence` rather than `already_exists`, prioritizing
  evidence integrity over occupation reporting
- trace sets remain unpersistable in production until the implementation,
  location, configuration, and wiring slices land
