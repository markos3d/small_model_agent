# ADR-0038 — Local Human-Scorer Authentication and Principal Binding

## Status

Accepted for Phase 5 authentication of one human scorer before an authenticated
completed-sheet submission. Durable scorer identity, scorer-provenance persistence,
schema, migration, reporting projection, lifecycle, and credential provisioning remain
outside this decision.

## Context

ADR-0037 requires authentication before SMC can identify the authority responsible for
all six rubric judgments in a completed sheet. The runtime is terminal-first and local,
has no identity provider or browser flow, and already treats explicitly selected bounded
files plus workspace configuration as local trust inputs. Existing submission persists a
completed sheet before any principal is established and must remain unchanged for version
1 compatibility.

An operating-system account is not accepted principal evidence because the process does
not verify account custody and account names are mutable and host-local. A CLI principal
option is forgeable. Password entry, a network provider, public-key infrastructure, and a
new cryptographic dependency add custody or deployment choices unsupported by the current
local architecture. Embedding a secret or proof in YAML or a command argument risks shell
history and configuration disclosure.

## Decision

### Boundary, issuer, namespace, and evidence

Authentication occurs at a new authenticated-submission application interface before the
completed scoring-sheet loader result is inspected or any completed-sheet or future
scorer-binding write is attempted. The existing unauthenticated version 1 submission
interface and `submit-scoring-sheet` command remain byte- and semantics-unchanged; the
authenticated path is a separate operation and CLI command.

The trusted issuer is one explicitly configured local authentication registry. The
workspace operator owns that registry and its filesystem permissions. The registry
declares one canonical non-empty `issuer_id`; principal identifiers are unique only
within that issuer namespace. One scorer owns one high-entropy opaque bearer proof file
and controls its filesystem permissions. Possession of proof bytes whose SHA-256 digest
matches exactly one registry entry authenticates that entry. The registry stores only
digests, never raw proofs. Duplicate issuer/principal/digest entries, malformed data,
unsupported format, unsafe file shape, or no unique constant-time digest match fail
closed.

Successful verification yields exactly one frozen
`canonical_authenticated_human_scorer_principal` version 1 value containing only its
format identity, `issuer_id`, and `principal_id`. This value is canonical authenticated-
principal evidence, not the future durable scorer identity and not a credential. It
contains no display name, email, operating-system account, proof, digest, role, group,
path, timestamp, or adapter evidence.

### Port, adapter, configuration, and ownership

The application owns one narrow authentication port accepting an explicit absolute proof
path and returning authenticated-principal evidence. The production local-registry
adapter owns bounded stable reads of the proof and configured registry, exact registry
decoding, SHA-256 calculation, constant-time comparison, and bare typed rejection versus
unavailability signals. Deterministic local doubles satisfy the same port in tests.

`benchmark.human_scorer_authentication.registry_path` is the sole new configuration
value, defaulting to `.smc/human-scorer-authentication.json` and resolved against the
project root. The adapter is constructed from that explicit resolved path and reads no
YAML itself. The registry is credential-custody material: `smc init` does not create,
replace, migrate, print, diagnose, or provision it. A missing or non-regular registry is
a composition precondition failure with corrective action to configure a provisioned
local registry; its path is never emitted.

### Submission binding and failure precedence

The authenticated coordinator calls authentication exactly once and first. Rejection
returns `authentication_failed`; operational inability returns
`authentication_unavailable`. Both are closed
`canonical_authenticated_human_scoring_sheet_submission` version 1 failures containing
no claimed or derived principal. Neither outcome loads, decodes, ingests, looks up, or
persists a completed sheet and neither can perform a future scorer-binding write.

After success the coordinator delegates once to the unchanged completed-sheet submission
coordinator. Existing loader, decoder, ingestion, trace lookup, and storage outcomes pass
through unchanged. A stored result is wrapped in authenticated-submission success that
retains by identity the authenticated principal and exact existing stored result. That
one principal is responsible for the complete sheet and every one of its task records and
six rubric judgments; per-task or per-rubric principals are invalid. Slice 33 keeps this
binding in memory only. Slice 34 will decide its durable identity and Slice 35 will replace
the write path as necessary to make sheet and provenance persistence atomic.

Authentication therefore precedes database and sheet preconditions on the new operation.
Within composition, configuration and registry preconditions precede proof verification;
after authentication, the unchanged submission order remains authoritative. No partial
authenticated success exists.

### Composition and sanitized CLI

The composition root alone loads configuration, validates the existing benchmark database
and local registry preconditions, constructs the local adapter, and composes it with the
existing submission chain. It performs no registry provisioning, database initialization
or migration, diagnostics, model execution, or network access.

The new command is:

```bash
smc benchmark submit-authenticated-scoring-sheet [PATH] \
  --sheet SHEET_FILE --authentication-proof PROOF_FILE [--format human|json]
```

It uses a new command-family failure exit code. Success reports only the existing safe
run ID, explicit sheet path, task count, and an `authenticated` status; it does not emit
issuer or principal fields. Authentication failure reports only the command, failed
status, closed contract, outcome, and reason. Later submission failures retain the
existing sanitized fields. Neither success nor failure emits the proof path.

Raw proof bytes, bearer secrets, registry bytes, proof digests, registry paths, proof
paths, issuer or principal claims from rejected input, filesystem identities, configured
adapter details, host details, and exception type or text never enter completed-sheet
bytes, trace evidence, stored authentication evidence, logs defined by this contract, or
CLI output. Successful canonical `issuer_id` and `principal_id` exist only in the in-memory
authenticated-principal evidence until the separate durable-identity decision.

## Constraints

- ADR-0019 through ADR-0037 and every existing version 1 scoring, persistence, report,
  aggregation, comparison, comparison-report, and CLI output contract remain unchanged.
- The immutable model-weights identity remains exactly `unsloth/Qwen3.8-27B-NVFP4` at
  Hugging Face Git revision `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`.
- Proof verification performs no network access and introduces no external identity or
  cryptographic dependency.
- This decision adds no scorer-identity persistence, table, migration, timestamp,
  lifecycle, retention, correction, replacement, threshold, judgment, ranking,
  significance, or automated-retrieval combination.

## Consequences

The local runtime gains a testable fail-closed authentication seam whose small evidence
surface can later bind immutable scorer provenance. Security is intentionally local:
anyone who can read a scorer's bearer proof can authenticate as that principal, and
anyone who can replace the operator-custodied registry controls the trusted namespace.
Deployments requiring stronger custody or remote federation need a new authentication
adapter and decision; they do not widen this version 1 evidence.
