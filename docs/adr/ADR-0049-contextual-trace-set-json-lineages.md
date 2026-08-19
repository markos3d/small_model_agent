# ADR-0049 — Contextual Trace-Set JSON Lineages

## Status

Accepted for Phase 5 baselines B–D. This decision fixes one shared additive in-memory
contextual trace family and three baseline-specific canonical JSON document identities. It
does not alter or accept any version 1 user-prompt-only document.

## Context

The contextual execution contracts share invocation and runtime semantics, but their input
authorities are not interchangeable. AGENTS.md owns one exact root file, manual selection
owns a suite manifest and ordered exact files, and SMC context owns a plan, repository/scan
continuity, and the complete successful Phase 4 JSON accounting chain. One undifferentiated
JSON identity would hide which evidence is mandatory and would encourage lossy optional
fields. Three entirely separate invocation/runtime trace models would duplicate identical
behavior and increase every caller interface.

The existing user-prompt-only decoder reconstructs its full graph because nearly all source
values are fixed by that baseline. Contextual preparations contain caller-owned operational
objects and deep baseline-specific evidence. Reconstructing them as user-prompt-only-shaped
objects, inventing loader paths, or omitting plan/accounting evidence would falsify lineage.

## Decision

Add shared `canonical_contextual_baseline_trace` and
`canonical_contextual_baseline_trace_set` version 1 in-memory identities. Each trace binds
one explicit canonical run ID to one exact contextual attempt and its exact observation.
Each set contains exactly one trace per observation, in canonical suite order, and requires
every trace to derive the same one of `agents_md`, `manually_selected_files`, or
`smc_context_packet`. Baseline identity remains derived from preparation evidence.

Allocate three canonical compact UTF-8/LF JSON serializer and decoder identities:

- `canonical_agents_md_trace_set_json` version 1;
- `canonical_manually_selected_files_trace_set_json` version 1;
- `canonical_smc_context_packet_trace_set_json` version 1.

Every document contains its identity, explicit run ID, baseline identity, the canonical
benchmark suite once, and task traces in suite order. Each task trace contains the exact
boundary-crossing invocation outcome and the four exact runtime-observation evidence
unions. It also contains the baseline-specific immutable input lineage:

- AGENTS.md: repository revision, canonical logical path, fixed size bound, and exact UTF-8
  content;
- manually selected files: the exact accepted canonical suite manifest once, and per task
  the repository revision, selected entry, ordered exact file path/content/byte-size
  evidence, aggregate bound and total, and exact canonical system input;
- SMC context packet: the exact accepted canonical suite plan once, and per task the
  repository revision and safe repository/scan identities, complete scan snapshot, selected
  plan entry, complete Phase 4 `ContextJsonTokenAccounting` value graph, and exact rendered
  system input.

Operational loader paths are not serialized by the new documents. They are neither input
identity nor permitted output evidence under ADR-0043/0044. Existing in-memory preparation
objects still retain them for local continuity, but persisted byte equality is defined by
the accepted immutable evidence projection above, not host path equality. Suite source
paths are likewise omitted from all new contextual documents; ADR-0020's legacy path field
remains unchanged only inside its closed user-prompt-only identity.

Decoders accept only their exact document identity and baseline-specific closed shape,
reject BOM, malformed UTF-8/JSON, duplicate keys, unsupported identity, schema failure, and
noncanonical bytes, and retain the exact accepted document plus a typed immutable decoded
evidence projection. They do not invent operational paths or claim to reconstruct the
original live preparation object graph. Canonical reserialization of the decoded projection
must reproduce the exact bytes. In-memory trace-set validation remains the serializer's
source authority; decoded persisted evidence becomes the authority for later sheets and
reports.

Serialization or decoding failures are sanitized and contain no prompt, output, context,
plan, manifest, selected content, scan, path, adapter, exception, or host detail in terminal
failure projection. Successful canonical documents are immutable stored evidence and may
contain only the exact fields explicitly accepted above.

## Consequences

The three baselines share execution code while their persisted evidence cannot be confused
or silently weakened. No resolved operational path enters new contextual storage. Later
schema version 4 can allocate one additive document table per JSON identity or an equally
closed discriminated table without touching schema-version-3 rows; that storage choice
requires its own ADR. This decision adds no persistence, CLI behavior, model/network use,
evidence correction, timestamp policy, retention, score, grade, or ranking.
