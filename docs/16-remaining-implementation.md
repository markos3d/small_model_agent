# Implementation status

The agreed scoped runtime implementation through Phase 8 is complete as of
2026-10-13. The [final implementation handoff](53-implementation-closeout-20261013.md)
records 1,991 passing tests, 15 Windows skips, real CLI planning, a model-generated
isolated patch with successful verification and exact rollback, failed-verification
automatic rollback, and a built/imported wheel with exact source and SQL contents.

## Delivered code

| Scope | Implemented behavior |
| --- | --- |
| Phases 0–1 | CLI, configuration, scanner, roles, Angular/Spring parsing, graph, manifests, incremental fingerprints and offline diagnostics. |
| Phase 2 | Validated knowledge/pattern inventories, precedence/filtering and read-only pattern candidate preview. |
| Phase 3 | Deterministic classification/ranking and live hybrid lexical/semantic/graph retrieval with filtering before external provider calls. |
| Phase 4 | Bounded context construction, source loading, token accounting and transient explanation contracts. |
| Phase 5 tooling | Frozen A–D preparations/runs, request audits, review exports and attributable human-scoring workflow; acceptance is separate below. |
| Phases 6–7 | Governed read-only tools, bounded MCP HTTP JSON adapter, durable runtime sessions, review and TTL cleanup. |
| Phase 8 | Explicit tracked-file patch previews, opt-in apply, trusted configured verification, guarded rollback and retained recovery journals. |
| Runtime quality | Verified excerpts/citations, scoped follow-ups with declaration/constant completion, missing-evidence gates, optional claim assessments/repair, saved profiles and bounded transport retries. |

All original source eligibility, Git/fingerprint boundaries and strict local validators
remain in force. Code checks do not approve arbitrary model conclusions. The final
read-only response remains `unverified_proposal`, even when it reports no missing evidence.

## Remaining acceptance, not unfinished implementation

- Attributable human evaluation of the retained real-work suite and A–D outputs.
- Human/curator acceptance of suite tasks and manual source selections.
- Serving/model-weight provenance and any accepted causal quality comparison.
- Configuration and live evaluation of optional embedding/reranker services if used.
- User feedback and real application/browser/DB testing in the chosen environment.

Human scoring cells remain blank. Existing AI assessments are not substituted for
human acceptance. Solar source/configuration and earlier benchmark/testing artifacts
are preserved; the synthetic patch tests do not establish Solar business correctness.

## Explicitly deferred extensions

Redis/distributed workers, stored-context persistence with ID-based `explain-context`,
pattern candidate writing/approval, broader MCP transports/authentication, and patch
creation/deletion/autonomous repair loops remain outside the agreed scoped delivery.
They are not silently enabled. Phase 9 remains optional. Their addition requires a
separately scoped implementation decision, rather than being treated as missing Phase 0–8 code.

## Evidence and use

Start with [the final handoff](53-implementation-closeout-20261013.md),
[CLI configuration](09-cli-and-configuration.md) and
[controlled execution](18-controlled-execution.md).
The detailed [roadmap](11-roadmap.md) preserves the slice history and original boundaries.
Historical evaluations and failed trials remain in their original files; the preceding
version of this status document is retained in the final closeout experiment bundle.
The latest local deliverable is `.smc/implementation-release-20261013.zip`.
