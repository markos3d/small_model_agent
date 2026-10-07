# Remaining roadmap implementation

This work continues the existing local implementation. The canonical benchmark and
context evidence formats remain versioned independently of the live planning runtime.

| Work | Status | Completion evidence |
| --- | --- | --- |
| Hybrid retrieval: semantic, lexical, graph, filtering and reranking | Implemented for live planning | Tests cover filtering before semantic calls, graph retrieval, identifier anchors and reranking; live embedding/reranker services still need configuration |
| Planning knowledge/pattern integration and bounded repair policy | Implemented | Scope, precedence, pattern absence, repair budget and per-attempt evidence are tested |
| Tool registry, phase policies, limits and loop detection | Implemented | Governor and CLI tests; live planning uses governed search |
| MCP adapter | Implemented with bounded scope | Explicit read-only bindings; MCP 2025-11-25 HTTP JSON mode; no SSE, OAuth or unrestricted model tool loop |
| Task sessions, durable reports and deterministic cleanup | Implemented | Memory and separate SQLite adapters, revision checks, TTL cleanup, sessions/review commands |
| Controlled patch execution, verification, diff review and rollback | Implemented experimentally; application disabled by default | Bounded model/imported proposals, explicit apply, configured test argv, guarded rollback and retained crash journals; see ADR-0054 |
| Four-baseline offline preflight | Implemented | Shared production input preparation, complete task diagnostics, checkout continuity and repeated message hashes; no model calls |
| Representative real-work suite | Three-task technical pilot executed; 24-task expansion prepared; human acceptance pending | All 11 categories; 60 tracked source paths and symbol anchors verified; 192 repeated offline preparations passed |
| Legacy benchmark tokenizer provisioning | Implemented and exercised | Immutable public revision, exact existing digest, bounded download and exclusive publication; no estimator migration |
| Four-baseline empirical validation | Incomplete; technical execution measured | 24 pilot attempts in 8 stored runs, 20 answers, 4 timeouts; all 6 B answers attempted unavailable tools; 2 separate longer-timeout diagnostics succeeded; no human scores |
| Frozen request audit and human review export | Implemented and exercised | Byte-exact production requests, drift/duplicate-run guards, raw-response diagnostics, metrics and blank sheets; offline escaped HTML review with mechanical flags |
| Redis | Deferred by roadmap | No distributed workers or concurrency requirement established |

Other deliberately deferred boundaries remain unchanged: production persistence for
`StoredContextPacket`/ID-based `explain-context`, pattern candidate writing/approval,
broader MCP transports/authentication, and execution creation/deletion/repair loops.
Runtime planning sessions are implemented separately and do not fill the stored-context
lineage. Canonical benchmark D still uses Phase 4 context construction rather than the
live planner's hybrid retrieval; their results must not be presented as interchangeable.

The empirical gate cannot be satisfied by passing local tests or by generating scores.
Actual model runs and attributable human assessments remain separate deliverables.

The existing user-approved target is `C:/workspace/qwen-worktree`, with its configured
Qwen endpoint. The previous availability answer and newer probes are retained locally.
Do not treat a structurally valid answer or matching citations as semantic verification.
One probe exposed a schema/decoder incompatibility that reduced prose to single characters;
the captured differential test and regression test established the cause and the fix.

The remaining work includes human acceptance of the prepared 24-task expansion,
broader comparable four-baseline runs, human evaluation and optional
embedding/reranker service activation. Model/network authorization for the named endpoint
and selected target source is already present in the 2026-09-07 user request. It does not
establish curator acceptance or model-weight provenance. See
[preflight and pilot evidence](20-benchmark-preflight-and-pilot.md). Phase 8 development
now proceeds under [ADR-0054](adr/ADR-0054-experimental-controlled-execution.md), separately
from empirical acceptance or default activation. Redis remains optional. See the
[planning guide](15-read-only-planning.md) and [execution guide](18-controlled-execution.md)
for actual supported commands and limitations.

The [technical pilot report](22-solar-technical-pilot-results.md) separates measured API
outcomes, code-backed observations and assistant quality judgments. Timeout mitigation
was tested with unchanged requests in a separate experiment; no missing pilot cell was
replaced. D's missing call-chain evidence, duplicated source and empty rules/pattern
sections remain measured improvement candidates. Its retrieval was not silently changed.

Latest verification on 2026-09-08: `uv run python scripts/check.py` passed lint,
formatting (688 files), strict mypy (331 source files), both import contracts and
**1,629 tests**, with **14 Windows symlink-privilege skips**, in 88.34 seconds of pytest
time. Nineteen new regression cases cover request drift/order/extra calls, timeout capture
without retry, duplicate run IDs, absent-database non-creation, immutable exports,
unavailable-tool markup flags, HTML escaping and mismatched sheet/metrics identities.
The 24 pilot attempts and all 144 null human rubric cells were checked against exported
raw responses and stored sheets. `git diff --check` passed; no commit or PR was created.

Previous verification on 2026-09-07: `uv run python scripts/check.py` passed lint, formatting,
strict typing, both import contracts, and 1,610 tests in the final run (138.17 seconds);
14 symlink tests were skipped because the Windows environment lacks that privilege.
The 25 added tests cover preflight failures/stability, production CLI preparation,
tokenizer rejection, absent-index non-creation, SQLite connection lifecycle, explicit
tokenizer provisioning failures/races and exact budget-exceeded diagnostics.
`git diff --check` passed. The previously completed synthetic live Qwen execution
probe passed generation, application, configured tests and exact rollback; its saved
session was read back through `smc review`. See the
[execution probe](19-controlled-execution-probe.md) for the decoder compatibility fix and
the [availability probe](17-availability-planning-probe.md) for unresolved real-work quality.
