# 03 — Repository Intelligence

## 1. Responsibility

Repository Intelligence converts a repository into structured artifacts and relationships.

It does not decide what goes into the prompt. It supplies evidence to retrieval.

## 2. Inputs

- repository root
- `.gitignore`
- optional `.smcignore`
- project configuration
- Git metadata
- parser configuration

## 3. Outputs

- artifact manifest
- symbol index
- dependency graph
- module map
- quality classifications
- artifact fingerprints
- scan report

## 4. Scanner rules

Always exclude by default:

- `.git`
- `node_modules`
- `dist`
- `build`
- `target`
- `.angular`
- coverage output
- binary files
- generated package caches

Generated source should be indexed only as `generated`, never as an approved pattern source.

## 5. Stack detection

### Angular indicators

- `angular.json`
- `@angular/core` dependency
- `.component.ts`
- `.component.html`
- `.component.scss`
- routes
- NgRx imports

### Spring indicators

- `pom.xml` or `build.gradle`
- Spring Boot dependencies
- `@RestController`
- `@Service`
- `@Repository`
- `@Entity`

### PostgreSQL indicators

- Flyway or Liquibase files
- SQL migrations
- PostgreSQL driver
- JPA entities
- database configuration

## 6. Initial classification heuristics

### Mock

Signals:

- path contains `/mock/`, `/mocks/`, `/fixtures/`
- symbol contains `Mock`
- large inline constant arrays resembling data
- comments contain `demo data`, `mock data`, `sample`
- file imports mock services

### Test

Signals:

- `.spec.ts`, `.test.ts`
- `src/test`
- JUnit/TestNG annotations
- Playwright/Cypress locations

### Storybook

Signals:

- `.stories.ts`
- Storybook imports
- path contains `.storybook`

### Generated

Signals:

- generated header
- known output directories
- OpenAPI generated packages
- source map markers

### Deprecated

Signals:

- `@Deprecated`
- deprecation comments
- path contains `/legacy/`
- architecture metadata
- Git tag or manual classification

Heuristics must emit confidence and reasons.

## 7. Code graph

Minimum node types:

- file
- symbol
- module
- Angular component
- Angular service
- Angular route
- NgRx action/reducer/effect/selector
- Spring controller
- Spring service
- Spring repository
- JPA entity
- migration

Minimum edges:

- imports
- calls
- injects
- implements
- extends
- declares
- uses_template
- uses_style
- handles_route
- persists_entity
- created_by_migration
- same_feature_module

## 8. Git intelligence

MVP use:

- last modified commit
- change frequency
- co-change relationships
- deleted/replaced files
- recent production usage

Do not treat recent modification as automatic quality.

Git history is a ranking signal, not a truth source.

## 9. CLI output

```bash
smc analyze
```

Produces:

```text
.smc/
├── repository.json
├── artifacts.jsonl
├── graph.json
├── scan-report.json
└── fingerprints.json
```

## 10. Acceptance criteria

- repeated scans skip unchanged files
- every indexed file has role and quality
- classifications include reasons
- Angular component links to template and style
- Spring controller links to service where statically inferable
- migrations link to affected tables where inferable
- mock and Storybook files are never classified as production
