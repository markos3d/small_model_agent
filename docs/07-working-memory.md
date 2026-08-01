# 07 — Working Memory

## 1. Purpose

Working memory stores temporary task state.

It is not the knowledge base and not chat history.

## 2. MVP implementation

Use an in-process store with optional SQLite persistence.

Interface:

```python
class SessionStore:
    def create(self, session): ...
    def get(self, session_id): ...
    def update(self, session): ...
    def delete(self, session_id): ...
    def expire(self): ...
```

Stored context packet writes use a separate narrow application boundary:

```python
class StoredContextPacketPersistencePort:
    def replace(self, session_id, packet): ...


class StoredContextPacketReadPort:
    def get(self, session_id): ...  # StoredContextPacket | None
```

The owning task-session id is the packet identity. Only successful packet
builds reach this port, and a later successful call for the same session
replaces the prior packet. The application use case composes the existing
packet builder and write coordinator from an explanation result and session id.
The separate lookup module returns an existing packet unchanged and translates
an adapter-facing `None` into an explicit typed `not_found` result carrying the
supplied session id. Production storage, lifecycle, retention, cleanup, and
persistence-failure behavior remain outside these interfaces.

## 3. Session contents

Allowed:

- task
- current phase
- selected artifact ids
- selected knowledge ids
- retrieval decisions
- reference to the stored context packet through the session id
- tool call summaries
- model outputs
- validation results
- counters and limits

Not allowed:

- arbitrary permanent company knowledge
- unreviewed model-generated rules
- secrets copied from environment
- entire repository snapshots
- indefinite conversational history

## 4. Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Analyze
    Analyze --> ContextBuilt
    ContextBuilt --> Planned
    Planned --> Completed
    Analyze --> Failed
    ContextBuilt --> Failed
    Planned --> Failed
    Completed --> Cleaned
    Failed --> Cleaned
    Cleaned --> [*]
```

## 5. Cleanup

Default:

- successful session TTL: 24 hours
- failed session TTL: 72 hours for debugging
- manual cleanup: `smc sessions clean`
- sensitive tool outputs: delete immediately after summarization

## 6. Redis decision

Redis is optional, not foundational.

Add Redis when:

- tasks run in separate processes
- tool workers are distributed
- sessions need shared TTL
- concurrent executions are common

Suggested key scheme:

```text
smc:session:<id>
smc:session:<id>:tool-calls
smc:session:<id>:decisions
```

Redis must not contain the canonical knowledge base.

## 7. Knowledge promotion

A session result may become persistent knowledge only through an explicit command:

```bash
smc knowledge propose-from-session <session-id>
```

The generated proposal requires human review.

## 8. Acceptance criteria

- a fresh task has no previous task memory
- session cleanup is deterministic
- Redis can be removed without changing domain logic
- no model output becomes permanent automatically
