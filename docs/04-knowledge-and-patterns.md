# 04 — Knowledge Layer and Pattern Library

## 1. Knowledge hierarchy

Conflict priority:

1. company mandatory rule
2. project mandatory rule
3. architecture decision
4. project recommendation
5. stack recommendation
6. general guideline

A lower-priority item cannot override a higher-priority mandatory item.

### 1.1 Phase 2 precedence classification

Each loaded knowledge item has an origin derived from the configured location
that supplied it: `company`, `project`, or `stack`. Origin is adapter-supplied
provenance; it is not front matter and must not be inferred from path names.

The read-only Phase 2 precedence policy classifies an item using the first
matching level:

1. `company` origin and `mandatory` priority
2. `project` origin and `mandatory` priority
3. `architecture_decision` kind
4. `project` origin and `recommended` priority
5. `stack` origin and `recommended` priority
6. `guideline` kind
7. `unspecified` when no documented level matches

Knowledge ordered by precedence uses `(precedence, id, source)` as its stable
sort key. This policy only classifies and orders already validated items. It
does not detect semantic conflicts, suppress lower-precedence items, select
knowledge for a task, filter by status or validity date, interpret scope, or
perform retrieval or ranking. The inventory and validation commands retain
their existing output and ordering contracts.

## 2. Filesystem format

```text
knowledge/
├── company/
│   ├── architecture.md
│   ├── security.md
│   └── coding-rules.md
├── project/
│   ├── modules.md
│   ├── frontend.md
│   └── backend.md
├── stack/
│   ├── angular.md
│   ├── spring.md
│   └── postgres.md
└── adr/
    └── ADR-0001-example.md
```

Each document should start with YAML front matter.

```yaml
---
id: rule-angular-no-direct-http
kind: rule
priority: mandatory
status: active
scope:
  stack:
    - angular
  artifact_types:
    - angular_component
tags:
  - architecture
  - http
---
```

## 3. Pattern library layout

```text
patterns/
├── angular/
│   ├── table-filtering/
│   │   ├── pattern.yaml
│   │   ├── component.ts
│   │   ├── component.html
│   │   └── facade.ts
│   └── reactive-form/
├── spring/
│   ├── rest-endpoint/
│   └── transactional-service/
└── postgres/
    └── additive-migration/
```

## 4. Pattern metadata

Only files named exactly `pattern.yaml` beneath the configured pattern directory
are pattern metadata. Associated source files are the regular sibling files in
the same pattern directory. Metadata and source paths are normalized,
repository-relative paths. Each metadata file must have the documented
`<pattern-directory>/<stack>/<pattern>/pattern.yaml` layout, and its `stack`
mapping must constrain that library stack.

```yaml
id: angular-table-filtering-v1
name: Angular table filtering
status: approved
quality: production
intents:
  - add_filtering
  - create_table
stack:
  angular: ">=17"
source:
  repository: customer-portal
  commit: abc123
allowed_copy:
  - structure
  - naming
  - control_flow
prohibited_copy:
  - identifiers
  - business_constants
  - mock_data
constraints:
  - component_uses_facade
  - no_direct_http
```

All shown metadata fields are required. Unknown fields are invalid. Lists must
be non-empty, contain unique symbolic identifiers, and are normalized
deterministically. Stack names are symbolic identifiers whose values are
non-empty compatibility constraints. Copy permissions and prohibitions must not
overlap, and `mock_data` must be prohibited. `source.repository` and
`source.commit` are required provenance.

The staleness fields `valid_from`, `valid_until`, and `replacement_id` are
optional. When both dates are present, `valid_until` cannot precede
`valid_from`; a replacement identifier uses the same identifier syntax as a
pattern identifier.

## 5. Anti-patterns

Anti-patterns are first-class domain knowledge represented by the separate
immutable `AntiPattern` model. They are not members of `KnowledgeKind` and do
not change the `KnowledgeItem` schema.

```yaml
id: anti-inline-mock-data
kind: anti_pattern
severity: high
match:
  artifact_roles:
    - production
  indicators:
    - large_inline_object_array
message: Production components must not contain inline mock data.
action:
  retrieval: exclude_as_pattern
  review: fail
```

The Phase 2 representation validates and normalizes this metadata without
performing matching, retrieval filtering, review enforcement, loading, or
inventory behavior.

## 6. Pattern approval workflow

MVP:

1. user runs the read-only `smc patterns propose <source>` preview
2. SMC validates the selected source files against the current completed scan
3. SMC displays exact candidate `pattern.yaml` metadata and a source-copy plan
4. user reviews the preview
5. a separately authorized future workflow may write the candidate
6. user explicitly marks a reviewed candidate `approved`
7. the approved pattern becomes eligible for normal selection

The LLM must not approve patterns.

### 6.1 Phase 2 proposal preview

The initial proposal command is deterministic and read-only:

```bash
smc patterns propose src/app/customer/customer-table.component.ts \
  --project . \
  --id angular-customer-table-v1 \
  --name "Angular customer table" \
  --stack "angular=>=17" \
  --intent create_table \
  --constraint use_facade \
  --allow-copy structure
```

The source is one repository-relative file or directory. A file selects exactly
that file. A directory selects only its direct regular-file children in
normalized path order. The command does not recursively traverse the input,
infer related siblings, consult the repository graph, or accept an artifact ID.
Existing pattern-library content cannot be used as proposal source.

A proposal requires:

- a resolvable Git `HEAD`
- a clean Git worktree; generated `.smc` state is excluded from this check
- a completed `smc analyze` scan
- a current source scan whose fingerprints exactly match that completed scan
- a configured primary stack
- explicit id, name, stack constraint, intents, constraints, and copy permissions
- every selected artifact to pass the centralized production-pattern safety policy
- an unused pattern identifier and destination

Generated status is always `candidate` and quality is always `production`.
`source.repository` is the configured project name and `source.commit` is the
current `HEAD`. The destination preview is
`<patterns>/<stack>/<id>/pattern.yaml`, with selected sources shown as sibling
copy destinations. The command always prohibits `business_constants`,
`identifiers`, and `mock_data`; `--prohibit-copy` adds further symbolic values.

No files or directories are created. The command does not write
`pattern.yaml`, copy sources, approve patterns, use an LLM, rank artifacts, or
select patterns for retrieval.

## 7. Staleness

Each knowledge item and pattern may define:

- `status`
- `valid_from`
- `valid_until`
- compatible framework versions
- source commit
- replacement id

Deprecated items remain searchable for explanation but are excluded from normal pattern selection.

### 7.1 Phase 2 default pattern eligibility

The read-only Phase 2 default eligibility policy classifies an already validated
pattern-library entry using its status:

- `approved` is eligible for normal pattern selection
- `candidate`, `deprecated`, and `forbidden` are ineligible

The policy returns a deterministic eligibility decision and reason. It does not
select patterns, provide a historical-use override, evaluate validity dates or
stack compatibility, interpret intents or constraints, perform retrieval or
ranking, or mutate pattern metadata. Those behaviors remain outside this Phase
2 slice. Pattern inventory and validation commands retain their existing output
and ordering contracts and continue to include every status.

The separate Phase 4 `explicit_intent_stack_approved_patterns` version 1
planner combines this status rule with explicit task intents and project-stack
versions. It requires exact symbolic intent overlap and compatibility with all
declared stack constraints, records every exclusion explicitly, and orders
decisions by `(id, metadata_path)`. This does not change Phase 2 inventory or
eligibility behavior.

## 8. Knowledge inventory

`smc knowledge list [PATH]` is a read-only inventory command. It loads and
validates the configured company, project, and stack knowledge locations through
the same `KnowledgeSourcePort` contract as `smc knowledge validate`, then lists
both active and deprecated knowledge.

Inventory listing is not task-scope selection or conflict resolution. It does
not perform conflict detection, priority resolution, semantic interpretation,
retrieval, ranking, task-scope filtering, or date filtering. Its deterministic
order is knowledge identifier followed by source path.

Invalid configuration returns exit code `2`. Invalid knowledge content returns
exit code `4`. Successful JSON output contains `command`, `status`,
`item_count`, `counts_by_kind`, `counts_by_status`, and `items`. Each item
summary contains only `id`, `kind`, `priority`, `status`, and `source`. No
filters, aliases, as-of-date behavior, or selection semantics are defined for
this command.

### 8.1 Phase 4 mandatory-rule task-scope selection

The separate `classified_task_mandatory_rules` version 1 context-builder
planner consumes this loader's complete validated inventory. It selects only
active mandatory items, applies conservative conjunctive matching against the
existing task classification, and orders the result with the Phase 2
precedence policy. Unresolved classification dimensions do not exclude
potentially applicable mandatory items. The complete inventory remains
unchanged as source evidence. This does not alter the inventory command and
does not evaluate validity dates or resolve semantic conflicts. The adjacent
`canonical_mandatory_rules_section` version 1 serializer projects only that
ordered selection one-to-one into immutable structured items while preserving
every knowledge value and the complete plan and inventory unchanged. It adds no
new knowledge selection or interpretation.

The adjacent `classified_task_architecture_constraints` version 1 planner
selects only active `architecture_decision` items from that preserved inventory.
It applies the same conservative task-scope rule and existing precedence order.
Items already emitted by the mandatory-rules section are excluded from a second
selection and their identifiers are exposed explicitly. No other knowledge kind
or status is used as a fallback. The complete inventory and serialized
mandatory-rules source remain unchanged.

## 9. Pattern inventory

`smc patterns list [PATH]` is a read-only inventory command. It loads and
validates the configured pattern library through the same source contract as
`smc patterns validate`, then lists every pattern status: `approved`,
`candidate`, `deprecated`, and `forbidden`.

Inventory listing is not normal pattern selection. It does not filter, rank,
select, or evaluate framework compatibility, validity dates, intents, or
constraints. Its deterministic order is pattern identifier followed by
metadata path.

Invalid configuration returns exit code `2`. Invalid pattern content returns
exit code `4`. Successful JSON output contains `command`, `status`,
`pattern_count`, `counts_by_status`, and `patterns`. Each pattern summary
contains `id`, `name`, `status`, `quality`, `metadata_path`, and `source_paths`.

## 10. Acceptance criteria

- mandatory rules can be selected by task scope
- the complete validated knowledge inventory is queryable without mutation
- approved patterns are distinguishable from ordinary source files
- mock data is explicitly prohibited from pattern copying
- deprecated patterns are excluded by default
- every included pattern has provenance
- the complete validated pattern inventory is queryable without mutation
- candidate pattern metadata and source copies can be previewed without mutation
