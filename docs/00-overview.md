# 00 — Project Overview

## 1. Purpose

SMC provides a controlled runtime around a smaller local LLM.

The runtime is responsible for deciding:

- which repository artifacts are relevant
- which company and project rules apply
- which examples are approved
- which examples must be excluded
- which tools are visible
- which workflow phase is active
- how much context is allowed
- when execution must stop

The LLM is responsible for:

- interpreting a bounded task
- reasoning over supplied evidence
- producing a plan
- generating a patch only in later phases
- explaining uncertainty

The LLM is not the system controller.

## 2. Primary user

The first user is one senior developer working in a company repository.

The system should first prove value for one person and one stack before supporting teams, multi-user sessions, distributed infrastructure, or autonomous agents.

## 3. Primary problem

Existing coding assistants frequently fail in large repositories because they treat every similar file as equally trustworthy.

A semantically similar Angular component may be:

- a production component
- a Storybook example
- a test fixture
- a deprecated implementation
- a mock-data demo
- generated code

SMC must distinguish these categories before any example reaches the model.

## 4. Design principles

### 4.1 Knowledge is not context

The knowledge base may be large. The context packet must be small.

### 4.2 Quality beats similarity

A less similar approved production pattern is more valuable than a highly similar mock component.

### 4.3 Read-only before autonomous

The first useful product is a context intelligence tool, not a coding agent.

### 4.4 Deterministic control around probabilistic reasoning

Workflow, permissions, budgets, and stop conditions are runtime concerns.

### 4.5 Every task starts clean

Task state is temporary. Persistent knowledge is promoted explicitly.

## 5. Non-goals for MVP

The MVP will not include:

- IDE extension
- multi-user server
- autonomous pull request creation
- automatic commits
- long-term conversational memory
- self-modifying prompts
- generic support for every programming language
- unrestricted MCP tool exposure
- a custom vector database
- Redis as a mandatory dependency

## 6. MVP definition

The MVP succeeds when it can:

1. scan an Angular/Spring/PostgreSQL repository
2. classify source artifacts by role and quality
3. load company, project, and stack rules
4. retrieve relevant approved patterns
5. exclude mocks, tests, demos, generated, and deprecated artifacts
6. build a bounded context packet for a task
7. explain why each item was included or excluded
8. compare Qwen with SMC context against Qwen with a static AGENTS.md

## 7. First proof

Given:

```text
Add server-side filtering to the customer table.
```

SMC should produce a packet containing:

- applicable Angular rules
- applicable Spring rules
- relevant customer component files
- relevant facade/service/controller paths
- one or two approved filtering patterns
- warnings about mock or Storybook files that were excluded
- token counts
- retrieval reasons

It should not edit any file.
