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
| Four-baseline empirical validation | Incomplete | Existing availability task and Qwen endpoint recovered; live planning probes are not the canonical four-baseline experiment |
| Redis | Deferred by roadmap | No distributed workers or concurrency requirement established |

The empirical gate cannot be satisfied by passing local tests or by generating scores.
Actual model runs and attributable human assessments remain separate deliverables.

The existing user-approved target is `C:/workspace/qwen-worktree`, with its configured
Qwen endpoint. The previous availability answer and newer probes are retained locally.
Do not treat a structurally valid answer or matching citations as semantic verification.
One probe exposed a schema/decoder incompatibility that reduced prose to single characters;
the captured differential test and regression test established the cause and the fix.

The remaining work includes a curated multi-task suite and comparable four-baseline runs,
human evaluation and optional embedding/reranker service activation. Phase 8 development
now proceeds under [ADR-0054](adr/ADR-0054-experimental-controlled-execution.md), separately
from empirical acceptance or default activation. Redis remains optional. See the
[planning guide](15-read-only-planning.md) and [execution guide](18-controlled-execution.md)
for actual supported commands and limitations.

Verification on 2026-09-07: `uv run python scripts/check.py` passed lint, formatting,
strict typing, both import contracts, and 1,585 tests; 14 symlink tests were skipped
because the Windows environment lacks that privilege. The synthetic live Qwen execution
probe passed generation, application, configured tests and exact rollback; its saved
session was read back through `smc review`. See the
[execution probe](19-controlled-execution-probe.md) for the decoder compatibility fix and
the [availability probe](17-availability-planning-probe.md) for unresolved real-work quality.
