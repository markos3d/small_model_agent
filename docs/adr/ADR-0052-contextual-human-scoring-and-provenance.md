# ADR-0052: Contextual human scoring and immutable provenance

## Status

Accepted for additive local Phase 5 human evaluation of the three contextual
baselines. This decision does not alter any `user_prompt_only` scoring-sheet,
submission, storage, provenance, report, aggregation, comparison, or CLI contract.

## Context

ADR-0049 and ADR-0050 give `agents_md`, `manually_selected_files`, and
`smc_context_packet` separate immutable trace-document namespaces. The same run ID may
therefore exist once in each namespace. The version 1 human-scoring lineage cannot be
widened: its document identities, decoded types, storage rows, and scorer provenance
mean exactly `user_prompt_only`.

Local Phase 5 readiness nevertheless needs editable sheets and accepted human judgments
for B-D. A run ID alone cannot own those artifacts, because it does not identify which
stored contextual trace document was judged. Context input evidence is authoritative but
does not belong in the editable scoring surface, where it would unnecessarily expose
large repository content and create another mutable copy.

Existing unauthenticated completed sheets are intentionally valid and permanently
unattributed. Repeating that legacy interval for new contextual evidence would weaken the
already accepted scorer-provenance boundary.

## Decision

### New baseline-aware document identities

One additive `canonical_contextual_human_scoring_sheet_json` version 1 identity covers
only B-D. Its root contains the format identity, run ID, suite ID, explicit contextual
baseline identity, the unchanged pinned model checkpoint, and one ordered task item per
stored contextual trace. Each item contains `(run_id, task_id)`, the exact suite task
evidence, the exact successful output or sanitized invocation-failure reason, and the
same six nullable strict integer rubric fields from zero through four.

The sheet does not copy contextual input evidence, runtime evidence, loader paths,
repository contents, scorer identity, timestamps, notes, totals, or reports. Its source
is the exact decoded ADR-0049 trace document. Production and ingestion perform one lookup
in the explicitly selected baseline namespace and require exact run, suite, task order,
task evidence, model result, checkpoint, and baseline continuity. A completed document
has all six scores for every task and retains its exact submitted bytes plus the exact
decoded source trace document.

The accepted completed-sheet identity is
`canonical_contextual_completed_human_scoring_sheet` version 1. The storage identity is
`canonical_contextual_completed_human_scoring_sheet_storage` version 1. Their owner is
the ordered pair `(baseline_identity, run_id)`, never run ID alone.

### Authenticated-only contextual submission

Contextual completed sheets have one submission command and it requires the existing
local human-scorer authentication proof. Authentication remains unchanged and occurs
before sheet loading. Successful ingestion creates the completed-sheet bytes and a new
`canonical_contextual_human_scorer_provenance` version 1 document in one SQLite
transaction. The provenance contains exactly its format identity, baseline identity,
run ID, and the unchanged canonical human scorer identity.

An exact repeated sheet-and-provenance pair is idempotent. Any different pair or partial
occupation fails closed without replacement. Contextual provenance cannot be attached
afterward. The existing `submit-scoring-sheet` and
`submit-authenticated-scoring-sheet` commands and all existing unattributed rows remain
unchanged; legacy rows cannot acquire provenance through the new path.

The additive commands are:

```text
smc benchmark scoring-sheet-contextual [PATH] --baseline agents_md|manually_selected_files|smc_context_packet --run-id RUN_ID
smc benchmark submit-authenticated-scoring-sheet-contextual [PATH] --baseline ... --sheet SHEET_FILE --proof PROOF_FILE [--format human|json]
smc benchmark report-scorer-provenance-contextual [PATH] --baseline ... --run-id RUN_ID [--format human|json]
```

Relative operational paths resolve under the repository root internally and are never
reported. Sheet success emits the editable JSON itself. Submission success reports only
command, stored status, baseline, run ID, and task count. Provenance-report success emits
only the provenance identity, baseline, run ID, canonical scorer-identity identity,
issuer ID, and principal ID. Failures use only the existing closed reason codes and safe
identities; rejected bytes, proof material, digests, paths, stored evidence, exception
text, adapter details, and host evidence never cross the terminal boundary. Existing
scoring-sheet, authenticated-submission, and scorer-provenance exit-code families are
reused; no exit code is added or renumbered.

### Schema version 5

Benchmark SQLite schema version 5 adds exactly two tables:

- `contextual_completed_human_scoring_sheets`
- `contextual_human_scorer_provenance`

Each has `baseline_identity`, `run_id`, and exact canonical `document` bytes, with a
composite primary key and a closed B-D baseline check. No version 1-4 table or row is
rewritten. The atomic adapter inserts both contextual rows under one transaction. Codecs
and validation remain application/domain responsibilities; the adapter stores opaque
bytes behind a baseline-aware port.

## Consequences

- Every contextual judgment is unambiguously bound to one baseline and one immutable
  stored trace document.
- Human reviewers see the task and model result needed for scoring without receiving a
  second editable copy of contextual repository evidence.
- New contextual completed sheets cannot enter an unattributed state.
- The existing authentication registry, proof custody, canonical scorer identity, and
  legacy provenance behavior remain unchanged.
- Schema version 5 is additive and requires initializer, diagnostics, packaging, and
  migration coverage.
- Aggregation, cross-baseline comparison, human reports, thresholds, ranking, statistical
  significance, empirical execution, model execution, and network access are not decided
  here.

## Rejected alternatives

- **Widen the version 1 user-prompt-only sheet or provenance.** This would reinterpret
  immutable evidence and storage rows.
- **Use run ID as the contextual owner.** The same run ID is valid in three distinct
  baseline namespaces.
- **Copy contextual input into the editable sheet.** It is unnecessary for the rubric,
  increases exposure, and creates mutable duplicate evidence.
- **Add unauthenticated contextual submission.** It creates a new unattributed interval
  despite an accepted authentication and atomic-provenance boundary.
- **Store parsed score columns.** Exact canonical bytes and application-owned decoding
  preserve the existing document-store architecture and immutable evidence.
