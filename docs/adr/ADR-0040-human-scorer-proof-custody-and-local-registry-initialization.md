# ADR-0040 — Human-Scorer Proof Custody and Local Registry Initialization

## Status

Accepted for Phase 5 proof custody and initialization of one new local human-scorer
authentication registry. Slice 37 is the exact implementation slice. Registry
administration, credential lifecycle, and proof generation remain outside this decision.

## Context

ADR-0038 authenticates a human scorer by matching the SHA-256 digest of one explicitly
selected opaque bearer proof against one configured local registry. Slice 33 implemented
the version 1 registry decoder, bounded stable reads, and the authentication adapter, but
left proof and registry provisioning outside SMC. ADR-0039 and Slice 35 then made the
successfully authenticated issuer-and-principal pair durable as immutable, run-owned
scorer provenance without turning credential material into benchmark evidence.

The existing decoder already expresses the smallest useful registry: one canonical
issuer and one principal-to-digest entry. SMC can safely remove hand-authored JSON from
that initial setup without taking custody of proof generation or becoming a general
registry administrator. Extending or replacing an existing trust source would require
rotation, revocation, recovery, authorization, and audit decisions that this slice does
not own.

## Decision

### Authority and proof custody

The human scorer creates one high-entropy opaque proof outside SMC and owns its entropy,
delivery, retention, storage, and filesystem permissions. The workspace operator owns
the issuer namespace, principal assignment, configured registry location, containing
directory, and invocation of initialization. Anyone able to read the bearer proof can
authenticate as that principal, while anyone able to replace the registry controls the
trusted local namespace.

SMC never generates, copies, replaces, recovers, prints, returns, persists, or modifies
proof bytes. During initialization it may read only the explicitly selected existing
proof file, and only to calculate the digest written into a new registry. Byte length and
file shape cannot establish how a proof was generated or how much entropy it contains;
SMC makes no entropy claim. The scorer and operator must arrange secure out-of-band proof
delivery and custody.

The proof remains credential-custody material. Neither its bytes, digest, path,
filesystem identity, nor derived adapter evidence becomes configuration, benchmark,
trace, scoring-sheet, provenance, report, diagnostic, or logging evidence defined by
this contract.

### Registry representation

Initialization creates exactly one `local_human_scorer_authentication_registry` version
1 document accepted directly by the ADR-0038 decoder. It contains exactly one canonical
non-empty `issuer_id` and exactly one principal entry with one canonical non-empty
`principal_id` and the lowercase 64-hex SHA-256 digest of the complete proof bytes.

The authoritative representation is UTF-8 JSON with this exact field order:
`format_identity`, `issuer_id`, `principals`; nested format-identity fields are `name`,
`version`; the sole principal fields are `principal_id`, `proof_sha256`. Serialization
uses ASCII escaping, rejects non-finite values, uses compact separators `,` and `:`, and
ends with exactly one LF. It is therefore exactly:

```json
{"format_identity":{"name":"local_human_scorer_authentication_registry","version":1},"issuer_id":"ISSUER_ID","principals":[{"principal_id":"PRINCIPAL_ID","proof_sha256":"LOWERCASE_SHA256"}]}
```

followed by one terminal newline. It stores no raw proof, proof path, display name,
email, operating-system account, role, group, timestamp, host evidence, or adapter
evidence. The existing authentication adapter consumes the result without a compatibility
mode or decoder change.

### Request, validation, outcomes, and precedence

The canonical application request is
`InitializeLocalHumanScorerAuthenticationRegistryRequest`, containing the supplied
`issuer_id`, supplied `principal_id`, one absolute operational proof path, and the
absolute configured registry destination. Paths are application inputs only and never
appear in domain results. The operation identity is
`canonical_local_human_scorer_authentication_registry_initialization` version 1.

Success is `LocalHumanScorerAuthenticationRegistryInitialized` with outcome
`initialized` and no issuer, principal, digest, or path fields. Failure is
`LocalHumanScorerAuthenticationRegistryInitializationFailure` with only the format
identity, one closed outcome, and one matching closed reason:

- `invalid_input`: `invalid_issuer_id`, `invalid_principal_id`, or
  `unsafe_authentication_proof`;
- `unavailable`: `authentication_proof_unavailable` or
  `registry_destination_unavailable`;
- `refused`: `registry_already_exists`;
- `failed`: `registry_storage_failure`.

The application coordinator validates issuer and principal identifiers with the exact
ADR-0038 grammar, `^[A-Za-z0-9][A-Za-z0-9._-]*$`, before invoking the initialization port.
It does not trim, normalize, case-fold, or otherwise create a second namespace. The
proof must resolve through the existing stable-read behavior to one unchanged regular
file containing 32 through 4096 bytes inclusive. These bounds are structural safety
checks only, not entropy verification. An explicit proof symlink may resolve to a stable
regular-file target just as it does for ADR-0038 authentication.

When multiple faults are observable, precedence is exact:

1. workspace configuration loading and destination resolution; invalid configuration
   remains `ConfigurationError` rather than an initialization result;
2. `invalid_issuer_id`;
3. `invalid_principal_id`;
4. a destination entry observed by the initializer, producing
   `registry_already_exists` without reading the proof;
5. an unavailable destination inspection, producing
   `registry_destination_unavailable`;
6. `unsafe_authentication_proof`, then `authentication_proof_unavailable`;
7. a destination created concurrently before exclusive creation, producing
   `registry_already_exists`;
8. destination creation unavailability, then any other closed
   `registry_storage_failure`.

An absent or unreadable proof is unavailable. A non-regular target, a target whose
identity or size changes around the bounded read, a short proof, or an oversized proof is
unsafe input. Existing state is neither malformed input nor storage unavailability and
is never decoded. Bare adapter markers carry no message, path, identifier, digest,
filesystem identity, exception type, exception text, or host detail. The coordinator
closes every adapter marker and every unclassified port exception into the sanitized
results above.

### Initialization port and adapter boundary

One `LocalHumanScorerAuthenticationRegistryInitializerPort` owns the external
initialization seam. It accepts the already identifier-validated request and returns
normally only after the complete registry has been flushed and closed. It otherwise
raises one of four argument-free typed markers: unsafe proof, unavailable proof, existing
registry, or unavailable destination. Any other exception is closed by the coordinator
as `registry_storage_failure`. No proof bytes, digest, serialized registry bytes, path,
or filesystem metadata crosses back through the port.

The production filesystem adapter owns destination inspection, the bounded stable proof
read, SHA-256 calculation, canonical registry serialization, direct exclusive creation,
stable writing, flushing, closing, and best-effort rollback. Its internal proof-reader
and registry-creator seams may be supplied deterministic doubles in adapter tests. The
application initializer double records only the non-secret request values needed to
verify sequencing and yields success or one bare typed marker; it never requires real
proof bytes or filesystem creation.

The application coordinator owns request sequencing, canonical identifier validation,
failure closure, and construction of sanitized results. Composition loads workspace
configuration and constructs only this coordinator and filesystem adapter. It does not
open or require the benchmark SQLite database and constructs no runner, model adapter,
trace store, scoring-sheet store, provenance store, diagnostics graph, or network
transport.

### Destination and creation semantics

The accepted logical setting `benchmark.human_scorer_authentication.registry_path`,
represented by the existing schema field
`benchmark.human_scorer_authentication_registry_path`, remains the sole destination; no
configuration field or schema version is added. The command resolves it against the
explicit repository root through the workspace configuration boundary. Slice 37 must
preserve the configured destination's final path component rather than resolving through
it, because eager final-component symlink resolution would make refusal impossible.
Existing authentication may continue to follow an explicitly configured registry
symlink for stable reads; initialization may not follow one.

Initialization requires an absent destination. A preflight non-following metadata check
refuses every existing file, directory, symlink, broken symlink, or other entry without
opening or decoding it. The adapter then creates the destination itself with an
exclusive-create primitive equivalent to `O_CREAT | O_EXCL | O_WRONLY`, adding
`O_NOFOLLOW` where available and requesting owner read/write permissions subject to
platform and process permission semantics. Exclusive creation is authoritative: it
cannot overwrite a destination created concurrently, and an already-existing result is
the same closed refusal as pre-existing state.

After exclusive creation, the adapter writes the exact canonical bytes in a loop until
all bytes are accepted; a zero-length write is failure. It flushes file contents to the
operating system's durable-storage boundary with the platform file-sync primitive and
then closes the descriptor before reporting success. This is a direct visible write, not
an atomic publish: readers may observe an incomplete file while initialization is in
progress, and filesystem or hardware guarantees beyond successful file sync are not
claimed. The contract does not claim portable directory-entry durability.

A positive short write continues the write loop. If a zero write, serialization failure,
write exception before completion, flush failure, close failure, or caught process
interruption occurs after creation, the adapter closes the descriptor if needed and
attempts rollback by unlinking the destination only when non-following metadata still
matches the file identity created by this attempt. Rollback failure is sanitized as
`registry_storage_failure`. Uncatchable termination, power loss, or failed rollback may
leave a partial destination. That entry is existing state on every later invocation and
must be refused, never inspected, completed, repaired, or replaced. This best-effort
rollback belongs only to the failed initialization attempt; it creates no later registry
deletion or lifecycle operation.

The proof preexists and is never modified, so the registry is the only new committed
file. Parent directories are not created. A missing, non-directory, inaccessible, or
otherwise unusable parent is `registry_destination_unavailable`. An existing malformed
or incompatible registry is still existing state and is refused without decoding,
migration, repair, or replacement.

### CLI and existing command boundaries

The command is:

```bash
smc benchmark initialize-human-scorer-registry [PATH] \
  --issuer-id ISSUER_ID \
  --principal-id PRINCIPAL_ID \
  --authentication-proof PROOF_FILE \
  [--format human|json]
```

Relative proof paths resolve against the explicit repository root and are never emitted.
Deterministic human and JSON success output contains only command
`benchmark initialize-human-scorer-registry` and status `initialized`. Failure output
contains only that command, status `failed`, the stable operation contract, the closed
outcome, and the closed reason. It echoes no identifier and adds no corrective action to
closed application results. Composition preconditions may retain the established safe
corrective-action convention, but may not name a path or identifier.

Exit code 14, `BENCHMARK_HUMAN_SCORER_REGISTRY_INITIALIZATION_FAILURE`, is allocated to
every closed initialization failure without changing an existing value. Invalid
workspace configuration retains exit code 2. Truly unexpected CLI or composition
failures retain exit code 1, and every exception is re-raised under the existing global
debug behavior. All non-debug output remains deterministic and sanitized.

`smc init` continues to create workspace configuration and databases but never creates a
proof or authentication registry. `smc doctor` diagnoses the configured workspace and
databases without reading, validating, hashing, provisioning, or printing credential
material. Authenticated submission retains its missing-registry precondition and every
existing output contract. Initialization neither requires nor opens a benchmark database
and performs no schema initialization or migration. The legacy unauthenticated
submission path remains unchanged.

## Constraints

- `canonical_authenticated_human_scorer_principal` version 1,
  `local_human_scorer_authentication_registry` version 1 authentication semantics,
  `canonical_human_scorer_identity` version 1, and
  `canonical_user_prompt_only_human_scorer_provenance` version 1 remain unchanged.
- Authenticated and legacy completed-sheet submission contracts and every scoring-sheet,
  reporting, aggregation, comparison, comparison-reporting, and scorer-provenance-report
  identity and output remain unchanged.
- Benchmark SQLite schema version 3, every stored document, configuration schema version
  1, and every existing CLI command and exit-code value remain unchanged.
- The immutable model-weights identity remains exactly `unsloth/Qwen3.8-27B-NVFP4` at
  Hugging Face Git revision `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`.
- This decision adds no implementation, proof generation, principal addition, registry
  mutation, merge, replacement, repair, migration, deletion, credential rotation,
  revocation, recovery, expiration, scorer lifecycle, retention, timestamp, audit log,
  post-hoc attribution, correction, threshold, judgment, ranking, statistical
  significance, stored report, automated-retrieval combination, model execution, or
  network access.

## Consequences

SMC can initialize the exact smallest registry its existing authentication adapter
already trusts while proof creation and custody remain outside the application. Direct
exclusive creation prevents overwrite and concurrent replacement, but portable
filesystems cannot guarantee that interruption leaves no partial file; any survivor is
deliberately refused and requires separate operator administration. Growing or changing
the registry remains blocked on future decisions that define credential and principal
lifecycle authority.
