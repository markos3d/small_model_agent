# Read-only planning with the served Qwen model

The [claim-assessment repair](52-claim-assessment-repair-20261013.md) retains up to two
strictly validated attempts over identical evidence, with separate budgets and summed usage.
Duplicate JSON members remain invalid; no repair grants semantic approval.

The [October 13 improvements](51-planning-improvements-20261013.md) add exact declaration
follow-ups, optional claim-support assessment, saved budgets and bounded transport retries.
`blocked_claim_support` withholds unsupported findings and implementation instructions;
raw proposals remain unchanged. Supported assessments are not semantic approval.

`smc plan` lets SMC gather repository evidence and ask the configured model for an
investigation or implementation proposal. The model receives no tools, shell, database
connection, patch writer, or test runner. Its answer is a proposal, not verified bug evidence.

```powershell
uv run smc analyze C:/workspace/qwen-worktree
uv run smc plan "Investigate POLL_INTERVAL_SECONDS and plant availability" --project C:/workspace/qwen-worktree --output C:/workspace/qwen-worktree/.smc/availability-plan.json
```

The command currently uses the existing `benchmark.runner` endpoint settings in the
target project's `.smc/config.yaml`. It uses the configured served-model ID, including
`unsloth/Qwen3.8-27B-NVFP4`, without claiming that the server proves a weight revision.
Configure `base_url` as the server root, for example `http://192.168.30.62:8080`, without
`/v1` or `/v1/models`.

## Source selection

The planner reads the last completed SMC scan. Source files must pass the existing
planning-source eligibility policy; a path with any ineligible artifact is excluded.
Ordinary sources retain the production-pattern policy. Existing migrations with approved,
approved-candidate or neutral quality can additionally be read when the original task
explicitly names migrations, database/SQL schema or constraints, or schema changes.
Mock, test, generated, deprecated and forbidden evidence remains excluded. JSON schema
alone does not open migration scope; model follow-up terms cannot widen it. Reading a
migration neither approves a reusable pattern nor authorizes changing applied SQL.
Every source read checks its parser-text SHA-256 against the recorded fingerprint.
Changed, unreadable, oversized, or escaping paths fail before generation. Source reads
are limited to 2 MiB per file. Root `AGENTS.md` and ancestor-directory `AGENTS.md` files
for selected sources are read separately, bounded to 128 KiB in total. Root absence is
explicit. Instructions carry their paths, content digests and applicable source paths;
deeper scopes take precedence for those paths. Sibling-directory rules are excluded.

Search grounds task words in eligible indexed paths, symbol names and camel-case
components when possible, retaining explicit underscore identifiers, short uppercase
technical identifiers such as CSV/SQL, and hyphenated names matching eligible paths.
Original query words also survive when they appear on the same eligible source line
as an initially grounded term. Grammatical and generic planning words do not serve as
anchors for this extension; it does not recursively widen the query or add unrequested words.
Snake-case parts and acronym boundaries such as `CSVParser` are searchable while exact
identifier matches are retained.
Snake-case queries also match contiguous normalized camel-case components: `plant_id`
finds `getPlantId()` while `plantIds()` and separated `plant.getId()` do not qualify.
Equivalent spellings count only once per line and retain the original query term in traces.
Boundary-aware matches cover both source text and paths. Scores discount terms frequent across eligible
nonempty files, retain the underscore-identifier boost, cap content occurrences at five
and count each path match once with weight three. Files tie-break by normalized path.
Each file contributes up to eight matched regions, with 35 preceding and 54 following
lines, merged when overlapping. A path-only match supplies the first 90 real source lines.
Empty and whitespace-only files supply no evidence and do not contribute to document
frequency. At most 16 files reach budget evaluation.

Live planning defaults to hybrid retrieval over lexical matches and indexed graph edges.
Graph proximity is weighted by the anchor's degree so ubiquitous imports do not dominate.
Multiple indexed relationships between the same file pair use their strongest confidence,
independent of edge order or direction. Same-file and zero-confidence edges do not
contribute candidates or dilute that degree. Lexical anchors retain deterministic order.
Up to two strong underscore or hyphenated identifier matches remain first even with a reranker.
Within the original task's migration scope, up to two lexically matching migration files
with visible table-definition hints follow those anchors. Comments, quoted identifiers,
string literals and dollar-quoted bodies are excluded from this lexical hint. It is
not a SQL validity check. This bounded coverage also survives reranking; it does not
apply to ordinary lexical-only selection or admit sources rejected by policy. Exact
duplicate contents are excluded before optional embedding calls. The optional semantic
and reranker adapters require separately configured services; the Qwen generation endpoint
does not imply that these services exist. Recency is explicitly unavailable. Historical
Git diffs and full call resolution remain outside this path.

The current trace identity is `live_hybrid_retrieval_v6`; migration scope, path-match terms and their
lexical score contribution are exposed. Strong identifier anchors are ordered by their
content score, so filename boosts do not displace explicit source-symbol evidence.
Migration definition anchors are identified explicitly in candidate traces.
See [the v6 retrieval comparison](37-live-retrieval-v6.md) for measured scope and
remaining omissions. Canonical benchmark D retains its original retrieval contracts.

Referenced `.github/instructions/*.instructions.md` documents are loaded when linked from
the selected AGENTS documents and matched by their `applyTo` globs. Reads remain bounded
to 128 KiB across instruction documents, with at most 32 referenced documents. Applicable
validated knowledge is retained in precedence order; approved patterns require explicit
task intents and stack versions. Absence is recorded. Mandatory rules are never trimmed to
make a packet fit, and unresolved semantic conflicts must remain explicit.

Results include retrieval candidates, exclusions, component evidence, selected paths,
excerpt digests, scoped instructions and exact prompt digests. This live path remains
independent of the canonical benchmark retrieval and token-estimator lineages.

## Structured answers and bounded follow-up

Production generation constrains each citation to a supplied source/line/quote combination.
Local validation still checks the complete answer. Missing evidence blocks implementation
steps in the served schema and the displayed answer shows investigations instead of raw
change recommendations. Inspect `implementation_status`: `blocked_missing_evidence`,
`unverified_proposal` or `unavailable`. Raw `proposal`/`raw_answer` remain review artifacts;
neither a no-gap status nor citation validity establishes semantic approval. See the
[quality work and tested profile](48-autonomous-quality-20261012.md).

The model must return one JSON object following `grounded_plan_v1`. It separates findings,
hypotheses, missing evidence, a recommendation, implementation steps and proposed regression
scenarios. Every finding needs at least one citation containing a supplied `source_id`, an
exact line number and a non-blank verbatim substring of that line. Unknown sources, lines
outside the supplied excerpts and mismatched quotes fail validation. Extra fields, duplicate
JSON members, invalid types and oversized answers also fail validation. Prose fields require
at least eight characters as a basic defense against degenerate answers; this is not a
semantic quality score. Quotes remain exact non-blank substrings and may be short.

The adapter sends the same schema through vLLM's `response_format` as well as describing it
in the prompt. Nonblank prose checks run locally without exporting a substring regex to
the constrained decoder. A live differential probe showed that the former `\S` pattern
reduced whole text fields to one character on the configured server.

Citation checks establish that the quoted text was supplied. They do not verify a conclusion's
semantic correctness. Empty findings and explicit evidence gaps are valid; a completed plan
can still require more investigation. Tests and implementation steps remain proposals.

By default, `--evidence-rounds 2` allows one follow-up after a valid, complete first answer.
The model can request precise code identifiers in `missing_evidence.search_terms`. SMC
searches up to six new identifiers over the same fingerprint-checked production sources.
Terms are taken in rounds across the model's separate evidence-gap lists, preserving
their order and removing duplicates, so one gap does not consume the entire limit.
Two- or three-character uppercase technical identifiers such as `UI`, `SQL` and `P1D`
are valid alongside ordinary identifiers of four or more characters. Lowercase short
words, one-character terms and path expressions remain invalid. SMC then
merges excerpts and keeps the first two original source files as anchors. The highest-ranked
genuinely new file follows them, then remaining original files cited by the validated
first-round proposal, then remaining new files and uncited original files. Repeated paths
enrich existing excerpts without consuming new-file slots. This prioritizes cited context
during broad follow-up searches while admitting new evidence; the 16-file cap and
actual token budget can still exclude files or lines. The planner evaluates the
context budget again with the applicable instructions. It calls the model again only if
additional source lines fit. `--evidence-rounds 1` disables this follow-up. Each generation
has its own `--maximum-output` allowance, so two rounds can consume twice that allowance.
Invalid or truncated answers never trigger evidence expansion. Repairs default to zero.
`--repair-attempts 1` permits at most one additional generation across the entire task after
schema or citation rejection. It retains the invalid attempt, adds validation feedback,
recounts the exact new messages, and uses at most the remaining output capacity when the
full configured output allowance no longer fits. It stops if no output capacity remains.
Truncation and
transport failures are not retried. With two evidence rounds and one repair, at most three
generations are possible; each has its own output allowance. `generation_output_limit`
records the actual cap for each attempt, round and final result; `maximum_output` remains
the configured upper bound. A repair with a smaller cap can still truncate, and is retained
as incomplete rather than retried or accepted without validation.

The `read_only_repository_plan_v2` result preserves each invoked round's exact messages,
prompt digest, selected evidence, raw answer, citation validation and token usage. Top-level
answer fields describe the last invoked round, with separate total token counts across
rounds and an explicit `evidence_expansion` status. If a follow-up answer is invalid, the
result is incomplete; the earlier valid answer remains available in the round history.
`answer` contains a human-readable rendering only for a complete validated proposal.
`raw_answer` retains invalid or truncated output for inspection. The prepared offline
artifact uses `prepared_read_only_repository_plan_v2` and includes the required answer schema.
`answer_attempts` inside each evidence round retains any repaired answer and its exact
messages, validation, and token usage. `tool_calls` contains bounded governor traces.

## Qwen3.8 tokenization

Planning uses the served model's `/tokenize` chat endpoint with the exact system/user
messages, generation prompt, and selected thinking mode. `--thinking` is the default;
`--no-thinking` explicitly disables it. Generation uses the same
messages and thinking option at `/v1/chat/completions`, with greedy temperature and a
bounded output. No local tokenizer file is required for this command.

The default complete window is 32,768 tokens, with 8,192 reserved for generation.
`--maximum-tokens` and `--maximum-output` can change them. The server-reported context
window is an additional upper bound. When full excerpts exceed it, the planner first
tries at most 180, 90, 45, 24 and 12 supplied lines per file, retaining up to eight strong
matching lines and nearby available lines. Path-only evidence retains initial lines.
It preserves exact text and real line numbers; gaps do not imply contiguous code.
Every changed representation is counted again with the same applicable instructions.
Only after these bounded steps does it drop the lowest-ranked whole source file and
recount, including instructions applicable to the retained sources. Mandatory knowledge
and instruction contents are never trimmed. `maximum_excerpt_lines` records the last
applied excerpt cap, or null when full excerpts fit. No fitting
source evidence means a closed failure, not an ungrounded model request.

The [October 10 live validation](38-live-planning-validation-20261010.md) records
three production CLI tasks, complete API-object captures, preserved failures and
validated durable sessions. These are technical diagnostics rather than human quality scores.

This live protocol does not alter immutable benchmark documents or pretend the old
`qwen35_27b_context_json_tokenizer` is Qwen3.8. The legacy `smc context` and canonical SMC
benchmark baseline still use their separately pinned estimator. Migrating that lineage
requires its own compatible versioned change.

## Offline preparation and saved output

```powershell
uv run smc plan "Investigate POLL_INTERVAL_SECONDS and plant availability" --project C:/workspace/qwen-worktree --prepare-only --output C:/workspace/qwen-worktree/.smc/availability-prepared.json
```

`--prepare-only` reads and selects real source evidence but makes no network call, including
embedding or reranker calls, and does not create a runtime session. Its
JSON contains the exact prepared messages and reports `model_invoked=false` and
`token_budget_status=not_checked`. It is not a model answer or a within-budget packet.
Run the normal command when the server is available; it revalidates current source and
performs real token accounting before generation.

`--output` creates a new UTF-8 JSON artifact and refuses existing files. Relative output
paths are relative to the command's working directory. The result is saved before it is
printed, and redirected stdout uses UTF-8 even on Windows legacy-code-page consoles.
Human model output is treated literally rather than as Rich markup. `finish_reason=length`
preserves a partial answer, marks it incomplete and returns nonzero status.

Qwen can consume the entire generation budget on reasoning before producing any final
answer. That response is preserved as incomplete with `generation_budget_exhausted`, not
misreported as a broken API. Reasoning text is not substituted for a final answer. Increase
the output budget and total window, or explicitly use `--no-thinking`; SMC never silently
changes modes or retries that answer. The result records the chosen mode.

## Runtime configuration and sessions

Existing configuration files work without a new section. Optional settings are:

```yaml
planning:
  retrieval: hybrid  # or lexical
  repair_attempts: 0
  persist_sessions: true
  task_intents: []
  stack_versions: []  # [{stack: angular, version: '21.0.0'}]
  embeddings: null    # {base_url: ..., served_model_id: ..., request_timeout_ms: 30000}
  reranker: null      # same endpoint fields; a separately served reranking model
  mcp_read_tools: []
  tool_limits:
    max_total_calls: 20
    max_same_tool_calls: 8
    max_identical_calls: 2
    max_failed_calls: 4
    max_phase_duration_seconds: 180
    max_output_bytes: 131072
```

Completed and invalid model proposals are saved to the project's separate
`.smc/runtime-sessions.db`. Successful sessions expire after 24 hours and unsuccessful
ones after 72 hours; `smc sessions clean` removes expired records. Expiry is cleanup-driven,
not a background deletion process. Configure `persist_sessions: false` to opt out.

```powershell
uv run smc sessions list --project C:/workspace/qwen-worktree
uv run smc review SESSION_ID --project C:/workspace/qwen-worktree --format json
uv run smc sessions clean --project C:/workspace/qwen-worktree
uv run smc tools list --project C:/workspace/qwen-worktree --phase plan
uv run smc tools call find_symbol --arguments '{"query":"POLL_INTERVAL_SECONDS"}' --project C:/workspace/qwen-worktree
```

`review` displays retained planning evidence, or diff/state/test results for an experimental
patch session. A planning session does not imply a patch was applied or verified. Patch
sessions follow the separate [controlled execution workflow](18-controlled-execution.md)
and active recovery journals are exempt from cleanup. The registry offers bounded indexed
reads, symbol and graph inspection, knowledge
and approved-pattern discovery, comparison and scope estimation. Direct CLI calls each start
a new task-local governor. The model's planning flow uses governed source search rather than
receiving an unrestricted tool-calling loop. No shell or write tool is registered.

MCP tools require explicit `local_name: mcp_NAME`, `remote_name`, `endpoint`, and
`read_only: true` configuration. The operator is responsible for that remote tool's
read-only capability; annotations supplied by an external server are not used as approval.
The adapter pins MCP 2025-11-25 and supports Streamable HTTP JSON-response mode. SSE,
authentication setup, newer protocol negotiation and remote tool discovery are not implemented.
Registered MCP tools are available through governed CLI calls and are not automatically
sent private repository contents by the planner.

Protocol references: [vLLM structured outputs](https://docs.vllm.ai/en/latest/features/structured_outputs/),
[vLLM scoring](https://docs.vllm.ai/en/latest/models/pooling_models/scoring/),
and [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports).

Use `--format json` for machine output. Closed failures identify unavailable servers,
invalid responses, stale sources, absent evidence and exceeded budgets without returning
transport bodies or exception details. `--debug` remains available for unexpected local
errors. No successful planning response implies that tests ran or project source changed.
