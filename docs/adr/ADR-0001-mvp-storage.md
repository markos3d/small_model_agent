# ADR-0001 — Use SQLite and Filesystem for MVP Storage

## Status

Accepted for MVP.

## Context

SMC needs persistent metadata and temporary task state. Redis was considered for working memory.

## Decision

Use:

- filesystem for knowledge documents and pattern source
- SQLite for metadata, traces, benchmark results, and optional persisted sessions
- in-memory session store by default

Redis remains an optional later adapter.

## Consequences

Positive:

- fewer services
- easier local setup
- deterministic debugging
- simpler backup
- lower implementation cost

Negative:

- not designed for distributed workers
- limited concurrent write throughput

## Revisit when

- multiple simultaneous tasks become common
- workers run in separate processes or machines
- session sharing is required
