# 09 — CLI and Configuration

Planning accepts saved `maximum_tokens`, `maximum_output`, `evidence_rounds`, `thinking`,
`request_retries`, `follow_up_declarations` and `verify_claims` settings. Explicit CLI options
override them. `--verify-claims/--no-verify-claims` controls the optional bounded claim-support
pass; it is not semantic approval. See [profile and measured limits](51-planning-improvements-20261013.md).

`planning.excerpt_selection` accepts `lexical` (the unchanged default) or `syntax`
(experimental Java/TypeScript method and event-pipeline body selection). Set it explicitly
in `.smc/config.yaml` only for an experiment; it is independent of `planning.retrieval`.
The [measured results and limits](46-source-excerpt-experiments-20261012.md) explain why
syntax selection is not enabled by default.

## 1. Commands

### Initialize

```bash
smc init
```

Creates:

```text
.smc/
├── config.yaml
├── cache/
├── index/
├── sessions/
└── reports/
knowledge/
patterns/
```

### Analyze repository

```bash
smc analyze
smc analyze --full
smc analyze --changed
```

### Build context

```bash
smc context "Add customer filtering"
smc context "Add customer filtering" --format json
smc context "Add customer filtering" --no-llm
```

### Explain context

```bash
smc explain-context <context-id>
```

### Pattern management

```bash
smc patterns list
smc patterns propose src/app/customer/customer-table.component.ts \
  --id angular-customer-table-v1 \
  --name "Angular customer table" \
  --stack "angular=>=17" \
  --intent create_table \
  --constraint use_facade \
  --allow-copy structure
smc patterns validate
```

`smc patterns list [PATH]` lists all validated pattern statuses as a
deterministic read-only inventory ordered by pattern identifier and metadata
path. It performs no retrieval filtering or selection. Invalid configuration
returns exit code `2`; invalid pattern content returns exit code `4`.

Its successful JSON object contains:

- `command`: `patterns list`
- `status`: `success`
- `pattern_count`
- `counts_by_status`
- `patterns`

Each pattern entry contains `id`, `name`, `status`, `quality`,
`metadata_path`, and `source_paths`. No filters, aliases, ranking, selection,
or as-of-date semantics are defined for this command.

`smc patterns propose <SOURCE>` is a read-only candidate preview. `--project`
sets the repository root and defaults to the current directory. `--intent`,
`--constraint`, `--allow-copy`, and `--prohibit-copy` are repeatable.
`--stack` uses `NAME=CONSTRAINT`; for example, `angular=>=17` represents the
constraint `>=17`.

The preview requires a clean Git worktree and resolvable `HEAD`, plus a completed
repository scan whose fingerprints still match current repository contents.
File input selects exactly one file; directory input selects direct regular-file
children only. Every selected artifact must pass the production-pattern safety
policy. The identifier and destination must not already exist.

Successful JSON contains:

- `command`: `patterns propose`
- `status`: `success`
- `mode`: `preview`
- repository-relative `input`
- `scan_id`
- proposed `destination`
- exact structured `proposal` metadata
- `metadata_yaml`
- ordered `source_files` entries with `source` and `destination`
- `warnings`

The proposed status is always `candidate`. No filesystem mutation, related-file
inference, graph discovery, LLM use, approval, retrieval, or ranking occurs.

Proposal failures use existing exit-code categories:

- `2`: invalid arguments, source path, stack, or configuration
- `3`: missing Git provenance, dirty worktree, missing scan, or stale scan
- `4`: invalid metadata, ineligible source, identifier collision, or destination collision
- `1`: unexpected failure

### Knowledge management

```bash
smc knowledge validate
smc knowledge list
```

`smc knowledge list [PATH]` lists active and deprecated knowledge as a
deterministic read-only inventory ordered by knowledge identifier and source
path. It loads through the existing `KnowledgeSourcePort` and performs no
conflict detection, priority resolution, semantic interpretation, retrieval,
ranking, task-scope filtering, date filtering, or selection. Invalid
configuration returns exit code `2`; invalid knowledge content returns exit
code `4`.

Its successful JSON object contains:

- `command`: `knowledge list`
- `status`: `success`
- `item_count`
- `counts_by_kind`
- `counts_by_status`
- `items`

Each knowledge entry contains only `id`, `kind`, `priority`, `status`, and
`source`. No filters, aliases, as-of-date behavior, or selection semantics are
defined for this command.

### Benchmark

```bash
smc benchmark run
smc benchmark report
```

### Diagnostics

```bash
smc doctor
smc sessions list
smc sessions clean
```

`smc doctor` checks local configuration and storage without contacting providers or
executing verification commands. Its ordered runtime checks are `llm-configuration`,
`embeddings-configuration`, `reranker-configuration`, `mcp-configuration`, and
`execution-configuration`. A provider `passed` result means its configuration is valid,
not that its endpoint, model, tokenizer or capabilities have been verified. Optional
absent providers and disabled patch application report `not_configured`. Configured
semantic providers unused by lexical retrieval and enabled application without test
commands produce actionable warnings, retaining exit code 0 if required checks pass.
`deferred-providers` now refers only to optional Redis.

## 2. Configuration

```yaml
project:
  name: customer-portal
  root: .
  stacks:
    - angular
    - spring
    - postgres

llm:
  provider: vllm
  base_url: http://localhost:8000/v1
  model: qwen-27b
  enabled_for_context_building: false

embeddings:
  provider: local
  model: BAAI/bge-m3

reranker:
  provider: local
  model: BAAI/bge-reranker-v2-m3

storage:
  metadata: sqlite
  path: .smc/smc.db
  session_store: memory

knowledge:
  company: knowledge/company
  project: knowledge/project
  stack: knowledge/stack

patterns: patterns

context:
  maximum_tokens: 10000
  model_output_reserve_tokens: 3000

retrieval:
  max_candidates: 100
  max_included_artifacts: 12
  exclude_roles:
    - mock
    - demo
    - storybook
    - generated
  exclude_deprecated: true

tools:
  shell_policy: last_resort
  max_total_calls: 20

observability:
  trace_enabled: true
  redact_secrets: true
```

The context keys above describe intended future CLI configuration and are not
yet part of the loaded configuration schema. `maximum_tokens` is the complete
model window. The total context maximum is derived by subtracting
`model_output_reserve_tokens`; with these values it is 7,000. The Phase 4
section-budget contract uses the same derivation for the capacity shared by all
sections. The repository-evidence handoff then passes only the canonical
`repository_evidence` allocation (2,590 with these values) to the existing
repository whole-input accounting and prefix-selection policy. These future
configuration values therefore describe a 10,000-token full model window, a
7,000-token total context maximum, and a distinct 2,590-token repository
section capacity.

## 3. Exit codes

- `0`: success
- `1`: general failure
- `2`: invalid configuration
- `3`: repository analysis failure
- `4`: knowledge or pattern validation failure
- `5`: context budget failure
- `6`: tool policy violation
- `7`: model provider failure

## 4. Output requirements

Every command supports:

- human-readable default
- `--format json`
- actionable errors
- no stack traces unless `--debug`

## 5. Acceptance criteria

- `smc init` is idempotent
- configuration is schema-validated
- `smc doctor` checks vLLM, embedding model, reranker, database, and repository
- commands work without Redis
- context-only mode works without vLLM
- pattern proposals can be reviewed without writing files or invoking an LLM
