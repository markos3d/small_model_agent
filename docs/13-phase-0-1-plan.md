# 13 — Phase 0 and Phase 1 Implementation Plan

## 1. Status and scope

This document records the architecture review and implementation plan produced
from documents `00` through `12`.

It covers:

- Phase 0 — repository and test harness
- preparation and implementation planning for Phase 1 — repository intelligence

It does not authorize implementation of later phases.

Phase 0 and Phase 1 must produce a deterministic, read-only repository analyzer.
LLM integration, embeddings, reranking, working memory, the Tool Governor,
knowledge retrieval, pattern workflows, benchmarking, and source modification
remain outside this scope.

## 2. Architecture review

### 2.1 Recommended Phase 0/1 boundary

Phase 0/1 should contain only three application use cases:

1. initialize an SMC project
2. analyze a repository
3. diagnose the local configuration and repository

The implementation should establish replaceable ports for later phases without
implementing those future subsystems.

### 2.2 Contradictions and ambiguities

#### Tool Governor scheduling

The Tool Governor document describes Analyze and Plan as MVP phases, while the
roadmap schedules the governor for Phase 7.

Decision for Phase 0/1:

- do not implement the Tool Governor
- repository access must still use a structured filesystem port rather than a
  shell API

#### Command scheduling

The initial command list includes benchmark execution, while benchmark support
belongs to Phase 5.

Decision for Phase 0/1:

- implement only `smc --help`, `smc init`, `smc analyze`, and `smc doctor`
- reserve other command names without implementing placeholder behavior

#### Diagnostics and optional providers

`smc doctor` is described as checking vLLM, embeddings, and reranking even
though these providers are introduced in later phases.

Decision for Phase 0/1:

- check only required and explicitly enabled capabilities
- report later providers as `not configured`, not as failures

#### Canonical storage

The architecture assigns metadata to SQLite, while repository analysis is also
described as producing JSON and JSONL files.

Decision for Phase 0/1:

- SQLite is the canonical metadata store
- JSON and JSONL files are deterministic, versioned exports

#### Artifact classification

`RepositoryArtifact` currently combines role, quality, and boolean flags without
defining precedence. This permits contradictory states such as
`role=production` with `mock=true`.

Decision for Phase 0/1:

- role is the primary structural classification
- quality is an independent assessment
- detected signals are evidence, not duplicate classification fields
- validation rejects internally inconsistent states
- classification always includes confidence and reason codes

#### Test artifact eligibility

Tests are prohibited as production examples but may still be legitimate test
patterns.

Decision for Phase 0/1:

- a test artifact can never be a production-pattern candidate
- a later test-specific task may select an approved test artifact

#### LLM in the runtime flow

The architecture diagrams show an LLM in the main flow even though repository
analysis and context generation must support deterministic operation.

Decision for Phase 0/1:

- no LLM port or adapter is required
- all scanning, parsing, classification, indexing, and export behavior is
  deterministic

### 2.3 Missing contracts

The following contracts must be defined before or during Phase 1:

- path normalization and symlink policy
- stable artifact identity
- parser result and partial-failure behavior
- classification reason codes and heuristic precedence
- manual classification overrides and their provenance
- deleted and renamed file behavior
- fingerprint algorithm and fingerprint schema version
- transaction boundary for a scan
- manifest schema versions
- deterministic output ordering
- maximum indexed file size
- text encoding and binary-file detection
- meaning and safety behavior of `unknown` role and quality

### 2.4 Complexity deferred beyond Phase 1

Do not implement the following in Phase 0/1:

- Redis
- vLLM or another LLM provider
- embedding or reranking providers
- task-session lifecycle
- Tool Governor and MCP adapters
- Git co-change analysis
- a complete call graph
- knowledge and pattern approval workflows
- benchmark runners
- a general shell execution adapter

Git integration in Phase 1 may record only the repository commit SHA associated
with a scan.

## 3. Proposed Python technology stack

### 3.1 Runtime and packaging

- Python 3.12 minimum
- `uv` for environment management, locking, and command execution
- `hatchling` as the build backend
- Typer for the CLI
- Rich for human-readable terminal output
- Pydantic 2 for validated data models
- `pydantic-settings` for configuration
- `ruamel.yaml` for YAML loading and future round-trip editing
- `pathspec` for `.gitignore` and `.smcignore` semantics

### 3.2 Parsing and persistence

- tree-sitter with pinned TypeScript and Java grammars
- limited deterministic heuristics when an AST relationship cannot be resolved
- standard-library `sqlite3` behind an application port
- standard-library `hashlib.sha256` for fingerprints
- standard-library `logging`

### 3.3 Development tooling

- pytest
- pytest-cov
- pytest-timeout
- Ruff for linting and formatting
- mypy in strict mode
- import-linter for dependency-boundary tests

SQLAlchemy, Alembic, NetworkX, structlog, Redis, and vector-database dependencies
are intentionally excluded from Phase 0/1.

## 4. Repository structure

Create the following structure:

```text
small_model_agent/
├── pyproject.toml
├── uv.lock
├── README.md
├── .gitignore
├── docs/
├── src/
│   └── smc/
│       ├── __init__.py
│       ├── __main__.py
│       ├── bootstrap.py
│       ├── cli/
│       │   ├── main.py
│       │   ├── errors.py
│       │   ├── output.py
│       │   └── commands/
│       │       ├── init.py
│       │       ├── analyze.py
│       │       └── doctor.py
│       ├── application/
│       │   ├── initialize_project.py
│       │   ├── analyze_repository.py
│       │   ├── diagnose_project.py
│       │   ├── dto.py
│       │   └── ports/
│       │       ├── source_repository.py
│       │       ├── source_parser.py
│       │       ├── artifact_index.py
│       │       ├── manifest_exporter.py
│       │       └── diagnostic_probe.py
│       ├── domain/
│       │   ├── artifact.py
│       │   ├── classification.py
│       │   ├── relationship.py
│       │   ├── repository.py
│       │   ├── scan.py
│       │   ├── policies.py
│       │   └── errors.py
│       └── adapters/
│           ├── configuration/
│           │   ├── model.py
│           │   └── yaml_loader.py
│           ├── filesystem/
│           │   ├── repository_source.py
│           │   ├── ignore_rules.py
│           │   └── file_inspection.py
│           ├── parsers/
│           │   ├── registry.py
│           │   ├── typescript_parser.py
│           │   ├── angular_analyzer.py
│           │   ├── java_parser.py
│           │   └── spring_analyzer.py
│           ├── persistence/
│           │   ├── sqlite_artifact_index.py
│           │   └── migrations/
│           │       └── 001_initial.sql
│           ├── export/
│           │   └── json_manifest_exporter.py
│           └── diagnostics/
│               └── local_environment.py
├── tests/
│   ├── architecture/
│   │   └── test_dependency_rules.py
│   ├── unit/
│   ├── integration/
│   ├── acceptance/
│   └── fixtures/
│       ├── angular_spring_repository/
│       └── expected/
└── scripts/
    └── check.py
```

The `.smc/`, `knowledge/`, and `patterns/` directories are outputs created in a
repository analyzed by SMC. They are not internal Python package directories.

## 5. Ports and dependency boundaries

### 5.1 SourceRepositoryPort

Responsibilities:

- traverse the repository
- apply built-in, `.gitignore`, and `.smcignore` rules
- normalize paths
- enforce the symlink and repository-root boundary
- inspect files and read supported text files

The shell must not be the primary implementation of this port.

### 5.2 SourceParserPort

Responsibilities:

- declare supported languages and file types
- parse a source snapshot
- return symbols, imports, annotations, and inferred relationships
- return warnings for partial or failed parsing

A parser failure for one file must not terminate the complete scan unless a
configured failure threshold is exceeded.

### 5.3 ArtifactIndexPort

Responsibilities:

- begin and complete a scan transaction
- upsert artifacts, classifications, relationships, and fingerprints
- mark missing artifacts as deleted or inactive
- read a complete, reproducible scan

The adapter must not expose SQLite-specific objects outside the adapter layer.

### 5.4 ManifestExporterPort

Responsibilities:

- export repository metadata, artifacts, relationships, scan reports, and
  fingerprints
- include a schema version
- use deterministic ordering
- write only repository-relative normalized paths

### 5.5 DiagnosticProbePort

Responsibilities:

- check project configuration
- check repository readability and `.smc` writability
- check SQLite availability
- report optional capabilities without requiring them

### 5.6 Dependency direction

```text
CLI → application → domain
                     ↑
                   ports
                     ↑
                  adapters
```

Rules:

- `domain` imports no CLI, adapter, SQLite, Typer, tree-sitter, or settings code
- `application` imports only domain types and ports
- adapters implement ports
- CLI performs argument parsing and presentation only
- parser adapters do not access persistence
- exporters do not scan the filesystem
- classification policies are deterministic and side-effect free

### 5.7 Production-pattern safety invariant

An artifact identified as mock, demo, Storybook, generated, or deprecated can
never be eligible as a production pattern, regardless of future lexical,
semantic, graph, recency, or reranker scores.

Artifacts with unknown quality are also ineligible by default.

## 6. Phase 0 issues

### P0-01 — Bootstrap the Python project

Deliver:

- `pyproject.toml`
- locked dependencies
- importable `smc` package
- development-tool configuration

Acceptance tests:

- a clean checkout can run `uv run smc --help`
- a clean checkout can run `uv run pytest`
- the Python package can be built successfully

### P0-02 — Enforce dependency boundaries

Deliver:

- domain, application, port, adapter, and CLI packages
- automated architecture tests

Acceptance tests:

- the test fails if domain imports an adapter or CLI module
- the test fails if CLI imports a persistence or parser adapter directly
- the test fails if one adapter imports another adapter without composition

### P0-03 — Define and validate configuration

Deliver:

- configuration model
- YAML loader
- defaults for Phase 0/1
- actionable validation errors

Acceptance tests:

- valid configuration loads successfully
- invalid enum values and paths return exit code 2
- unknown keys are rejected
- relative paths resolve from the configured project root

### P0-04 — Implement idempotent initialization

Deliver:

- `smc init`
- initial `.smc/config.yaml`
- required runtime directories

Acceptance tests:

- two consecutive invocations produce the same state
- existing user configuration is never overwritten silently
- JSON and human-readable output both describe created and existing resources

### P0-05 — Define the CLI output contract

Deliver:

- human-readable output
- `--format json`
- centralized exit-code mapping
- debug-controlled tracebacks

Acceptance tests:

- machine output is valid JSON
- logs do not corrupt JSON stdout
- errors do not show tracebacks without `--debug`
- documented failures return documented exit codes

### P0-06 — Create the fixture repository

Deliver a small Angular/Spring fixture containing:

- production code
- tests
- mocks
- Storybook files
- generated files
- deprecated files
- Angular component/template/style relationships
- Spring controller/service relationships

Acceptance tests:

- fixture contents cover every required role
- expected artifact and relationship manifests are versioned

### P0-07 — Establish SQLite storage

Deliver:

- initial schema
- schema-version tracking
- transactional scan boundary

Acceptance tests:

- a new database receives the expected schema version
- repeated opening and migration is idempotent
- a failed scan leaves no partially committed active scan

## 7. Phase 1 issues

### P1-01 — Implement repository traversal and ignore rules

Deliver:

- filesystem source adapter
- built-in exclusions
- `.gitignore` support
- `.smcignore` support
- file-size, binary, and encoding handling

Acceptance tests:

- ignored paths are not indexed
- binary and cache artifacts are skipped with reasons
- a symlink resolving outside the repository is not read
- exported paths are normalized repository-relative paths

### P1-02 — Implement incremental fingerprints

Deliver:

- versioned SHA-256 fingerprint records
- unchanged-file detection
- deletion handling

Acceptance tests:

- unchanged files are not parsed again
- changed files are parsed again
- deleted files are absent from the active scan
- unchanged repeated scans produce stable results

### P1-03 — Detect repository stacks

Deliver deterministic indicators for:

- Angular
- Spring
- PostgreSQL

Acceptance tests:

- the fixture detects all configured stacks
- every detection has evidence
- insufficient evidence does not silently create a positive detection

### P1-04 — Classify artifact role and quality

Deliver:

- role classification
- quality classification
- confidence
- reason codes
- conflict precedence
- manual override model with provenance

Acceptance tests:

- every indexed artifact has role, quality, confidence, and reasons
- mock, Storybook, generated, and deprecated artifacts are never production
- conflicting signals have a deterministic result
- manual overrides are visible in the scan explanation

### P1-05 — Implement the TypeScript and Angular adapters

Deliver:

- TypeScript parsing
- Angular component detection
- component/template/style links
- common standalone and NgModule support

Acceptance tests:

- components link to their templates and styles
- standalone and NgModule fixture examples work
- imports and declared symbols are recorded
- one malformed file does not fail the entire scan

### P1-06 — Implement the Java and Spring adapters

Deliver:

- Java parsing
- controller, service, repository, and entity detection
- common constructor-injection relationships

Acceptance tests:

- Spring annotations are classified correctly
- a constructor-injected service links to its controller
- relationships that cannot be inferred remain unknown
- parser warnings are included in the scan report

### P1-07 — Implement the repository index

Deliver:

- artifact persistence
- classification persistence
- relationship persistence
- fingerprint persistence
- scan metadata

Acceptance tests:

- a scan is committed atomically
- stable artifact IDs survive content-only changes
- previous scan metadata remains explainable
- adapter-specific database values do not leak into domain models

### P1-08 — Export deterministic manifests

Deliver:

- `repository.json`
- `artifacts.jsonl`
- `graph.json`
- `scan-report.json`
- `fingerprints.json`

Acceptance tests:

- each format includes `schema_version`
- two unchanged scans produce byte-stable exports
- every path is relative and uses `/`
- exported relationships reference existing artifact IDs

### P1-09 — Implement `smc analyze`

Deliver the complete Phase 1 application flow.

Acceptance tests:

- the fixture scans successfully with exit code 0
- the summary includes classification counts and warnings
- JSON output conforms to its schema
- a partial parser failure is reported without hiding successful results

### P1-10 — Implement Phase-aware diagnostics

Deliver `smc doctor`.

Acceptance tests:

- Python, configuration, repository access, `.smc` access, and SQLite are checked
- unavailable Redis, vLLM, embedding, or reranking providers are not failures
  when disabled
- every failing check includes a suggested corrective action

### P1-11 — Enforce production-pattern safety

Deliver a centralized domain policy that later retrieval phases must reuse.

Acceptance tests:

- parameterized tests reject mock, demo, Storybook, generated, and deprecated
  artifacts
- test artifacts are rejected for production-pattern use
- unknown-quality artifacts are rejected by default
- no ranking score can override a rejection

### P1-12 — Complete the Phase 1 acceptance suite

Acceptance tests:

- full and incremental fixture scans pass
- expected Angular and Spring relationships exist
- every artifact is classified with evidence
- no prohibited artifact is marked as production-pattern eligible
- output is reproducible across unchanged runs

## 8. Human confirmation required

The following decisions remain proposed until confirmed:

1. Use Python 3.12 as the minimum version.
2. Use tree-sitter as the parser foundation, with limited deterministic
   fallbacks.
3. Treat SQLite as canonical and JSON as export only.
4. Allow symlinks only when their resolved target remains inside the repository.
5. Store manual classification overrides in `.smc/classifications.yaml`.
6. Permit test artifacts only for test-specific future retrieval, never as
   production patterns.
7. Derive stable artifact IDs from normalized path, artifact kind, and optional
   symbol identity, not file content.
8. Cover Angular standalone and NgModule projects, Maven and Gradle, and Spring
   constructor injection in Phase 1.
9. Use a default maximum indexed source-file size of 2 MiB with a configuration
   override.
10. Require Linux CI and support WSL as the initial developer workflow; native
    Windows is not a Phase 1 exit criterion.
11. Record only repository commit SHA from Git in Phase 1 and defer history
    analysis.
12. Block artifacts with unknown quality from production-pattern eligibility.

## 9. Phase exit criteria

### Phase 0 is complete when

- `smc --help` works
- `smc init` is idempotent
- all tests run locally
- configuration and output contracts are validated
- dependency-boundary tests pass

### Phase 1 is complete when

- a target Angular/Spring/PostgreSQL repository scans successfully
- production, test, mock, demo, Storybook, generated, deprecated, and unknown
  roles are distinguishable
- classifications contain confidence and reasons
- Angular component/template/style links work
- common Spring controller/service relationships work
- unchanged scans are incremental and reproducible
- manifests are versioned and deterministic
- prohibited artifacts are never production-pattern eligible

No Phase 2 implementation should begin until the human-confirmation decisions
in this document are resolved.
