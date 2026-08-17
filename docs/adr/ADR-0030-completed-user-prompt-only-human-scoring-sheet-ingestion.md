# ADR-0030 — Completed User-Prompt-Only Human Scoring Sheet Ingestion

## Status

Accepted for the Phase 5 version 1 in-memory ingestion of one completed human-edited
`user_prompt_only` scoring sheet. Authentication, scorer identity, timestamps,
filesystem loading, CLI behavior, lifecycle, retention, persistence, aggregation,
correction time, and report generation remain unresolved.

## Context

ADR-0029 fixes one exact editable
`canonical_user_prompt_only_human_scoring_sheet_json` version 1 document projected
from one complete stored trace set. Its six rubric slots admit JSON `null` or a
strict integer from 0 through 4, and the producer initializes every slot to `null`.
ADR-0029 deliberately defines production only: it does not decide how edited bytes
are decoded, when a sheet is complete, or how an edited task item is verified
against immutable stored evidence.

The stored trace-set lookup seam already returns one canonical trace set for a
validated run ID or closed `not_found`, `storage_unavailable`, and
`invalid_stored_evidence` results. The scoring sheet repeats the run, suite,
baseline, model-checkpoint, task, expected-evidence, invocation-result, and
per-task trace identities needed to detect edits outside the six score fields.
Automated retrieval scores remain a different evidence lineage: they compare
retrieval observations with expected evidence and retain exact ratio counts,
whereas the six rubric integers are human judgments of model-result quality.

Alternatives considered and rejected:

- **Accepting any parseable JSON object with recognizable score fields** is
  rejected. It would discard ADR-0029's byte-exact document identity and permit
  duplicate keys, reordered fields, alternate encodings, and edited source evidence.
- **Accepting partially scored sheets** is rejected for version 1. A collection
  containing `null` cannot establish one completed judgment per rubric dimension,
  and no lifecycle or draft-state contract exists.
- **Trusting the sheet's copied trace and task evidence** is rejected. The sheet is
  human-editable and cannot become authority for its own binding; immutable stored
  trace evidence remains the comparison source.
- **Matching task items by ID while tolerating order changes** is rejected. Canonical
  trace order is part of ADR-0029's exact document, and silently normalizing an edit
  would erase evidence that the submitted bytes were changed structurally.
- **Persisting accepted scores or producing aggregates and reports during ingestion**
  is rejected. Acceptance, custody, and interpretation are separate authorities;
  joining them would decide lifecycle and report semantics implicitly.
- **Combining human scores with automated retrieval scores** is rejected. The two
  score types have different sources, scales, and meanings, and ADR-0029 already
  fixes their separation.

## Decision

### Exact in-memory decoding and canonicality

The version 1 ingestion boundary accepts exactly one explicitly supplied `bytes`
value. It performs no filesystem access and applies these checks in order:

1. reject a UTF-8 BOM
2. decode strict UTF-8
3. parse exactly one JSON value while rejecting every duplicate object key
4. reject a well-formed format identity other than
   `canonical_user_prompt_only_human_scoring_sheet_json` version 1
5. validate the exact closed ADR-0029 root, nested, conditional invocation-result,
   trace-identity, task-evidence, and score-field schema, with no extra or missing
   field and strict JSON types
6. deterministically re-encode the parsed sheet with ASCII escaping, two-space
   indentation, ADR-0029 field order, LF line endings, and exactly one terminal LF,
   and require byte equality with the supplied value

The closed decoding reasons are exactly `utf8_bom_not_allowed`, `malformed_utf8`,
`malformed_json`, `duplicate_json_object_key`, `unsupported_document_identity`,
`schema_validation_failed`, and `noncanonical_document`. Unlike the internal
trace-set decoder, a scoring-sheet decoding failure carries neither the submitted
bytes nor canonical replacement bytes: prompts, ground truth, and model output are
sensitive review material, so failure evidence contains only the decoder identity,
failed outcome, and closed reason. No exception text or parsed fragment crosses.

The decoder admits both `null` and strict integer 0-through-4 score values because
that is the ADR-0029 document schema. Booleans, floating-point values, strings, and
integers outside 0 through 4 fail schema validation. Completion is a later ingestion
judgment, not a second JSON shape.

### Stored-trace verification and completion

One application coordinator consumes the exact decoding result and the existing
`UserPromptOnlyTraceSetStorageCoordinator`. A decoding failure returns unchanged by
identity and performs no storage access. A decoding success supplies its root
`run_id` to exactly one existing storage-coordinator lookup; the shared run-ID rule
is used, and an invalid run ID is schema-validation failure before lookup. Closed
`not_found`, `storage_unavailable`, and `invalid_stored_evidence` lookup results pass
through unchanged.

For a found canonical trace set, the coordinator verifies the task bindings in this
fixed precedence:

1. `foreign_task_binding` when any item's trace run ID differs from the root run ID,
   or any task ID is absent from the stored trace set
2. `duplicate_task_binding` when an expected task ID occurs more than once
3. `missing_task_binding` when any stored task ID has no item
4. `reordered_task_binding` when the complete unique expected task IDs do not follow
   canonical stored trace order

This precedence makes a replacement by an unknown task foreign rather than both
foreign and missing. Extra foreign items are foreign; repeated expected items are
duplicate; a proper subset is missing; and only an exact set in a different order is
reordered. No item is silently dropped, deduplicated, sorted, or rebound.

After binding succeeds, every non-score field — root run ID, suite ID, baseline,
the model checkpoint, every trace identity, task field, expected-evidence value, and
invocation-result field — must equal the exact ADR-0029 projection of the found trace
set. A difference returns `source_evidence_mismatch`. In particular, the checkpoint
must remain exactly `unsloth/Qwen3.8-27B-NVFP4` at Hugging Face Git revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`; a model name alone, branch, tag,
tokenizer digest, configured served-model ID, or another checkpoint is a mismatch.

Only after source verification does the coordinator judge completion. If any of the
six rubric fields in any task item is `null`, it returns `incomplete_scores`; there
is no partial success and no inferred default. Otherwise it returns one immutable
`canonical_user_prompt_only_completed_human_scoring_sheet` version 1 value retaining
the exact submitted bytes, the exact found trace set by object identity, and exactly
one task-keyed six-score record per stored trace in canonical order. The success
contains no total, average, threshold, pass/fail judgment, reviewer, timestamp,
signature, note, or automated retrieval score.

The ingestion-owned closed failure contract is
`canonical_user_prompt_only_human_scoring_sheet_ingestion` version 1. Besides the
decoder failures and unchanged storage lookup results, its reasons are exactly
`foreign_task_binding`, `duplicate_task_binding`, `missing_task_binding`,
`reordered_task_binding`, `source_evidence_mismatch`, and `incomplete_scores`.
Ingestion failures expose only their stable contract identity, failed outcome, closed
reason, and the validated root run ID when the failure occurs after decoding. They
never expose submitted bytes, canonical bytes, task IDs, score values, prompts,
expected evidence, model output, storage details, paths, or exception text.

### Boundary

Version 1 ingestion is pure decoding plus one read-only stored-evidence lookup and
in-memory verification. It does not identify or authenticate a scorer, assert who
edited the bytes, timestamp acceptance, load a file, add a CLI command, mutate the
stored trace set, persist a completed sheet or its scores, define draft/correction
lifecycle or retention, aggregate rubric values, calculate correction time, generate
a report, or combine human judgments with automated retrieval observations, scores,
aggregations, or comparisons. Each of those requires a later decision.

## Constraints

- ADR-0019 through ADR-0029 remain unchanged; stored trace evidence stays immutable
  and authoritative for every copied non-score field.
- Human rubric scores remain separate from `BenchmarkRetrievalObservation`,
  `BenchmarkRetrievalScore`, `BenchmarkRetrievalScoreSet`, retrieval aggregations,
  comparisons, and their scorer.
- The immutable weights identity remains exactly `unsloth/Qwen3.8-27B-NVFP4` at
  revision `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`.
- Tests exercise only in-memory bytes and existing storage doubles or temporary
  SQLite databases; no model or real network access is introduced.
- This decision adds no code: the decoder, completed-sheet and ingestion-result
  contracts, coordinator, and tests are the next slice.

## Consequences

Positive:

- acceptance proves that only rubric slots changed and that every score remains
  attached to the exact immutable stored task trace
- byte-exact canonicality and closed task-binding failures make accidental editor
  reformatting, omission, duplication, reordering, and foreign insertion visible
- a completed in-memory value is useful to later persistence or reporting slices
  without granting either authority now
- failure output is safe to surface without leaking sensitive review content

Negative:

- ordinary editors that change indentation, key order, escaping, or line endings
  produce a noncanonical failure even when the visible values are equivalent
- one missing rubric value rejects the whole sheet, so draft workflows require a
  future lifecycle decision
- ingestion requires the original stored trace database to verify copied evidence
- accepted scores disappear when the process ends until a separate persistence
  contract is decided and implemented
