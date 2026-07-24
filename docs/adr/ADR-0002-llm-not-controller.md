# ADR-0002 — The LLM Is Not the Runtime Controller

## Status

Accepted.

## Context

Smaller models frequently make poor tool-selection and workflow decisions when given unrestricted autonomy.

## Decision

The runtime controls:

- workflow state
- visible tools
- budgets
- stop conditions
- retry limits
- persistent knowledge promotion

The LLM performs bounded reasoning inside that framework.

## Consequences

Positive:

- fewer loops
- predictable permissions
- easier testing
- model replacement is easier

Negative:

- more orchestration code
- less agent flexibility
- workflows must be designed explicitly
