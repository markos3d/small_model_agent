# 09 — CLI and Configuration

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
smc patterns propose src/app/customer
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
  max_tokens: 10000
  output_reserve_tokens: 3000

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
