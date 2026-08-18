# ADR-0037 — Authenticate Before Identifying Human Scoring Authority

## Status

Accepted as the Phase 5 decision gate for human-scorer identity. A human-scorer
authentication contract and its authenticated-principal binding must be selected before
SMC can define or implement scorer identity. This decision adds no identity schema,
adapter, configuration, diagnostics, persistence, composition, or CLI behavior.

## Context

ADR-0029 through ADR-0032 close the version 1 human scoring-sheet, ingestion,
persistence, and submission contracts. One exact completed sheet contains all six rubric
judgments for every task of one run, is identified and owned solely by that `run_id`, and
is persisted as the exact submitted canonical bytes. ADR-0033 through ADR-0036 derive
human-only reports, exact aggregations, comparisons, and comparison reports from that
same authoritative stored sheet. Every accepted contract deliberately excludes scorer
identity and authentication.

The production submission boundary currently accepts an explicitly selected filesystem
document. Neither the loader, submission coordinator, composition root, nor CLI receives
an authenticated principal, a trusted identity issuer, or credential-verification
evidence. The caller-supplied path is operational evidence only. The benchmark database
therefore proves which immutable judgments were accepted for a run, but it cannot prove
which human or organizational authority made them.

The requested identity would not be incidental metadata. It would assert which human
scoring authority is responsible for all six completed rubric judgments in the sheet.
That assertion would become durable provenance used by persistence, lookup, reports,
aggregations, and comparisons. Its owner and canonical representation cannot be selected
independently of the mechanism that establishes the principal at the submission boundary.

Alternatives considered and rejected:

- **A required CLI `--scorer-id` string** is rejected. Any caller could assert any value;
  validation of its spelling would not authenticate its owner. Calling that value scorer
  identity would turn an unauthenticated attribution claim into false authority evidence.
- **A name, email address, username, or local operating-system account** is rejected.
  These values are mutable, namespace-dependent, reusable, and not verified by the
  current process. They cannot be canonical global or deployment-local authority without
  an issuer and authentication contract.
- **A generated UUID or content digest** is rejected. A UUID would identify a record, not
  the responsible authority; a digest would identify bytes, not a human principal.
- **A separate post-submission attribution row** is rejected before authentication. It
  would remain forgeable, could be attached by someone other than the scorer, and would
  introduce an unattributed interval and lifecycle semantics the current immutable
  submission contract does not own.
- **Embedding a scorer field in the existing version 1 scoring-sheet document** is
  rejected. It would change ADR-0029's exact bytes and ADR-0030 through ADR-0032's closed
  ingestion, persistence, and submission contracts while still providing no proof of the
  asserted value.
- **Inferring identity from a configured workspace, database path, sheet path, process,
  or network endpoint** is rejected. Those are operational locations, not human
  principals, and sanitized-output rules intentionally prevent host details from becoming
  domain evidence.

## Decision

SMC cannot responsibly define a human scorer identity before selecting the authentication
contract that establishes the scorer principal at the submission boundary. Slice 31
therefore records the prerequisite and stops. It does not select a scorer identifier,
issuer namespace, canonical representation, credential form, verification adapter,
configuration source, database representation, migration, lookup, report field, or CLI
option.

For future decisions, the following ownership boundary is fixed:

- A **human scoring authority** is the authenticated principal that a future accepted
  authentication contract establishes as responsible for all six completed rubric
  judgments in one immutable completed scoring sheet.
- A **human scorer identity** is the future canonical, durable representation of that
  authenticated principal. It must be derived from or bound to successful authentication;
  an unverified caller-supplied label is not scorer identity.
- One authority applies to the complete sheet and all of its task-level rubric judgments.
  Version 1 has no basis for different authorities per task or rubric.
- The authentication decision must determine identity ownership and issuer namespace,
  canonical principal evidence, how successful authentication reaches submission, which
  component binds it to the accepted completed sheet, and how authentication failure
  closes before persistence.
- Only after that decision may a scorer-identity slice decide immutable persistence,
  idempotency and conflict behavior, lookup and report projection, composition ownership,
  and sanitized CLI success and failure output. Those later choices must keep credentials,
  secrets, tokens, raw authentication responses, and exception text out of stored domain
  evidence and CLI output.

Until that prerequisite is accepted, the existing completed sheet remains an immutable,
authoritative record of the judgments only. It is unattributed: SMC makes no claim about
who made or submitted them. Existing reports, aggregations, comparisons, and comparison
reports must not infer or display a scorer.

## Failure closure, composition, and output consequences

No new failure reason is introduced in this slice. Authentication failures cannot be
named responsibly until the authentication boundary, verifier outcomes, and retry or
challenge ownership are selected. The current submission composition and its closed
loader, decoder, ingestion, trace-lookup, completed-sheet-storage, configuration,
precondition, and unexpected-failure mappings remain exact and unchanged.

The composition root gains no identity or authentication collaborator. The CLI gains no
credential, scorer, issuer, or identity option and emits no new success or failure field.
Existing sanitized-output conventions remain authoritative: no exception text, database
detail, resolved target, sheet bytes, scores, prompts, expected evidence, or model output
crosses a failure boundary. A future authentication decision must additionally classify
credential and principal evidence before any safe CLI projection can be selected.

## Constraints

- ADR-0019 through ADR-0036 remain unchanged, including every version 1 scoring-sheet,
  ingestion, storage, submission, report, aggregation, comparison, and comparison-report
  identity and output.
- The benchmark SQLite schema remains version 2. No table, column, migration, packaging
  entry, expected diagnostic table, configuration field, or diagnostic check is added.
- The immutable model-weights identity remains exactly
  `unsloth/Qwen3.8-27B-NVFP4` at Hugging Face Git revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`.
- No timestamp, lifecycle, retention, correction, replacement, correction time, threshold,
  pass/fail judgment, ranking, statistical significance, or automated retrieval
  combination is introduced.
- This decision adds documentation only. There is no responsible Slice 32 scorer-identity
  implementation until the authentication prerequisite is accepted.

## Consequences

Positive:

- SMC does not misrepresent an arbitrary caller assertion as proven human authority.
- Identity ownership, canonical representation, submission binding, persistence, lookup,
  reporting, composition, and sanitized output remain aligned with one future trusted
  principal source.
- Every accepted version 1 contract and output remains byte- and semantics-unchanged.

Negative:

- Persisted completed sheets remain deliberately unattributed.
- Human-score reports, aggregations, comparisons, and comparison reports cannot identify
  or group by scorer yet.
- The requested scorer-identity implementation is blocked on an additional decision.

## Exact next required decision

**SLICE 32 — HUMAN-SCORER AUTHENTICATION AND AUTHENTICATED-PRINCIPAL BINDING DECISION**

Select the authentication boundary, trusted issuer and principal namespace, canonical
authenticated-principal evidence, verification adapter and configuration ownership,
submission-time binding and failure closure, and sanitized CLI treatment. Do not yet
implement scorer-identity persistence or modify the existing version 1 scoring-sheet
contracts.
