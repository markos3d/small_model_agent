# 08 — Tool Governor

## 1. Problem

Exposing all MCP or runtime tools directly to a smaller model creates a large and unreliable decision space.

The Tool Governor reduces that space.

## 2. Workflow states

```mermaid
stateDiagram-v2
    [*] --> Analyze
    Analyze --> Plan
    Plan --> Execute
    Execute --> Verify
    Verify --> Done
    Analyze --> Failed
    Plan --> Failed
    Execute --> Failed
    Verify --> Failed
```

MVP supports only `Analyze` and `Plan`.

`Execute` and `Verify` are implemented later.

## 3. Phase policies

### Analyze

Allowed:

- `search_code`
- `read_file`
- `find_symbol`
- `inspect_graph`
- `read_knowledge`
- `find_pattern`

Blocked:

- `apply_patch`
- `write_file`
- `git_commit`
- unrestricted shell

Exit condition:

- target scope identified
- mandatory rules loaded
- at least one approved pattern found or absence recorded

### Plan

Allowed:

- all Analyze tools
- `compare_patterns`
- `estimate_change_scope`

Blocked:

- all write tools

Exit condition:

- plan references concrete files
- risks recorded
- no unresolved mandatory rule conflict

### Execute

Future phase.

Allowed:

- `apply_patch`
- narrow test commands
- `git_diff`

Blocked:

- commits by default
- destructive shell
- broad filesystem writes

### Verify

Future phase.

Allowed:

- tests
- lint
- diff inspection
- pattern compliance review

## 4. Structured tools before shell

Priority:

1. domain-specific structured tool
2. generic structured tool
3. shell fallback

The model should not construct platform-specific shell commands for ordinary repository operations.

## 5. Tool visibility

The model receives only tools allowed in the active phase.

It must not receive descriptions of blocked tools.

## 6. Call limits

Default:

```yaml
max_total_calls: 20
max_same_tool_calls: 8
max_identical_calls: 2
max_failed_calls: 4
max_phase_duration_seconds: 180
```

## 7. Loop detection

Stop or replan when:

- identical call repeated
- same file read repeatedly without new decision
- alternating calls produce no state change
- failure count exceeded
- token or time budget exceeded

The governor records a loop signature.

## 8. Failure policy

On failure:

1. classify failure
2. store concise tool result
3. retry only when parameters materially change
4. otherwise return control to TaskController
5. TaskController may replan once
6. second failed plan terminates task

## 9. MCP integration

MCP servers are adapters behind the governor.

The model should not see a flat list of every MCP tool.

Example:

```text
Task: Angular component analysis
Visible tools:
- search_code
- read_file
- find_angular_component
- inspect_component_dependencies
```

Database and Git write tools remain hidden.

## 10. Acceptance criteria

- blocked tools cannot be invoked
- model tool list changes by phase
- repeated identical calls terminate
- shell is not used when a structured tool exists
- every tool call is traced with phase and reason
