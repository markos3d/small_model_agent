# ADR-0041 — Phase 5 Empirical Completion Gate

## Status

Accepted after the Slice 37 repository audit. Phase 5 remains in progress: its
deterministic local `user_prompt_only` foundation is complete, but the phase may
not be declared successful and the coding-execution gate may not open until the
documented four-baseline experiment has produced comparable evidence.

## Context

Slices 1 through 37 built the canonical benchmark suite and retrieval-scoring
contracts, one executable `user_prompt_only` baseline, immutable trace storage,
human scoring and exact comparison, authenticated scorer provenance, and local
registry initialization. Those contracts make a benchmark run reproducible and
reviewable, but they do not establish the Phase 5 objective: whether SMC improves
the pinned model on real repository tasks.

Declaring Phase 5 complete from contract coverage alone is rejected because no
accepted evidence compares all four documented baselines. Implementing the other
baselines as variants of `user_prompt_only` is also rejected: `agents_md`,
`manually_selected_files`, and `smc_context_packet` each require distinct input
authority, evidence lineage, and failure closure that the existing trace document
does not own. Inventing those policies while filling an implementation gap would
make the benchmark answer a different question from the one documented.

## Decision

Phase 5 has two separate completion conditions:

1. **Local benchmark readiness** requires deterministic suite loading, baseline
   preparation and orchestration contracts, immutable trace and human-score
   evidence, sanitized reporting, and scorer-provenance custody. Slice 37
   completes the currently accepted local `user_prompt_only` readiness boundary.
2. **Empirical Phase 5 completion** requires authorized execution of the four
   documented baselines over one accepted real-work benchmark suite and evaluation
   against the existing success criteria in `docs/10-benchmark-and-observability.md`.
   Contract existence, test doubles, fixtures, or a single baseline cannot satisfy
   that gate.

The next implementation tranche must begin with three separate decisions, in this
order where dependencies permit:

- **Slice 40 — AGENTS.md baseline input and evidence decision**: select which
  repository instruction files are authoritative for a pinned task, their order,
  exact prompt placement, bounded loading, and closed missing or unsafe-input
  behavior.
- **Slice 41 — manually selected files baseline authority decision**: select who
  chooses files, how that selection is represented and bound to a task and
  repository revision, exact content ordering, size limits, and failure closure.
- **Slice 42 — SMC context-packet baseline lineage decision**: select the exact
  Phase 4 representation consumed by the benchmark, its repository and task
  continuity, whether transient JSON is sufficient or a new immutable persisted
  benchmark input is required, and its failure closure.

Only after those decisions are accepted may later slices implement the three
baseline preparations and runners, generalize trace persistence and CLI ownership,
produce comparable retrieval, context-size, runtime, and human-score evidence, and
run the empirical gate. A decision may reuse the existing OpenAI-compatible
transport and immutable checkpoint only when it preserves the exact model-weights
identity and does not pretend that operational served-model configuration proves
the checkpoint revision.

## Failure closure, compatibility, and exclusions

Until Slices 40–42 are accepted, unsupported baselines remain unsupported; they do
not fall back to `user_prompt_only`, omit missing evidence, or enter the existing
`canonical_user_prompt_only_trace_set` version 1 document. The configuration schema
remains version 1, the benchmark SQLite schema remains version 3, exit codes 1–14
remain allocated as implemented, and every existing command and canonical document
remains byte- and semantics-unchanged.

The immutable model-weights identity remains exactly
`unsloth/Qwen3.8-27B-NVFP4` at Hugging Face Git revision
`7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108`.

This decision adds no model execution, network access, credentials, external
infrastructure, benchmark task data, threshold, grade, ranking, pass/fail
conclusion, statistical-significance policy, timestamp, audit log, retention,
correction, registry or credential lifecycle, mutable scorer profile, post-hoc
attribution, or immutable-evidence mutation.

## Consequences

The roadmap can distinguish a completed local foundation from the still-open
empirical objective and cannot silently cross into Phase 6 or coding execution.
The remaining local work is concrete, but it is intentionally blocked on three
product and evidence-lineage decisions; the final experiment additionally requires
authorized model execution, a real benchmark suite and repository revisions, and
the configured local serving infrastructure.
