# ADR-0026 — OpenAI-Compatible User-Prompt-Only Production Runner Adapter

## Status

Accepted for the Phase 5 version 1 production runner adapter for the canonical
user-prompt-only run specification only. Suite-level run orchestration, run-ID
coordination, YAML configuration and CLI wiring, authentication, timestamps,
lifecycle, retention, report, and CLI behavior remain unresolved.

## Context

The runner seam is implemented and narrow: the port exposes only
`invoke(run_specification) -> UserPromptOnlyRunnerResponse`, whose response
carries exactly the same specification object and raw generated text or
`None`. The executor owns closed sanitized failure mapping — every adapter
exception becomes `runner_exception`, and inconsistent, missing, invalid, or
empty output becomes its closed reason — and constructs the canonical
invocation result. No production adapter exists; only the deterministic test
double has ever crossed the seam.

The closed runtime-observation contract already commits the observable
surface: evidence is the OpenAI-compatible API protocol with the API-reported
`vllm` identity, an optional `vllm-<version>-<hex>` system fingerprint,
caller-observed monotonic milliseconds, the complete API `usage` triple, and
the closed `stop`/`length` finish reasons. The adapter is therefore not free
to choose an endpoint family; this decision fixes the adapter against the
already-accepted one. The four evidence unions — runtime, elapsed-time,
token-count, and termination — are per-invocation runtime facts only the API
caller can observe, yet the port response deliberately carries none of them,
so some channel must carry them without widening the accepted seam.

Alternatives considered and rejected:

- **Widening the runner port or response to carry observation evidence** is
  rejected. The invocation-result contract fixes the response as
  specification plus raw text, the trace-set JSON and every downstream
  contract are accepted against that shape, and ADR-0020 explicitly reserves
  new evidence for a future contract version.
- **The text-completions endpoint with local chat-template rendering** is
  rejected. It moves chat-template execution and tokenization identity into
  the adapter with no pinned template artifact, and the closed
  `enable_thinking` choice maps naturally onto the chat endpoint's template
  arguments, not onto raw text completion.
- **Streaming responses** are rejected. Evidence would arrive fragmented,
  `usage` and `finish_reason` capture differs per deployment, and byte-exact
  output capture is simplest from one complete response body.
- **A third-party HTTP client dependency** is rejected. One blocking
  non-streaming POST needs only the standard library; the dependency surface
  stays closed.
- **Adding YAML configuration fields or CLI flags now** is deferred, not
  reopened. `smc benchmark run` remains a future slice; following the
  ADR-0024 discipline, the adapter is constructed from explicitly supplied
  values and reads no configuration.
- **An authentication surface** is rejected as speculative for the local
  vLLM deployment; a deployment requiring credentials needs its own decision.

## Decision

The production adapter is `OpenAiCompatibleUserPromptOnlyRunner` in
`smc.adapters.runners.openai_compatible_user_prompt_only_runner`, satisfying
the unchanged `UserPromptOnlyRunnerPort`. Its obligations are fixed as:

- **Endpoint contract.** One invocation issues exactly one blocking,
  non-streaming HTTP POST of one UTF-8 JSON body to the fixed path
  `/v1/chat/completions` under the configured base URL, with content type
  `application/json`, and reads one complete response body. No retry,
  fallback, redirect following, connection reuse, or streaming exists in the
  contract.
- **Configuration surface.** The adapter is constructed from one frozen
  explicit `OpenAiCompatibleRunnerEndpointConfiguration`: `base_url` (an
  `http` or `https` URL with a host, no query, no fragment, and no trailing
  slash), `served_model_id` (a non-empty string), and `request_timeout_ms`
  (a strict positive integer bounding each blocking socket operation; an
  exceeded bound is an ordinary sanitized invocation failure). No YAML
  field, environment variable, or CLI flag is read.
- **Request mapping.** The closed run specification maps onto exactly these
  request fields and no others: `model` is the configured served-model
  identifier; `messages` is the specification's exact single `user` message
  with no system message; the closed greedy strategy maps to exactly
  `temperature: 0` with no other sampling field; `max_new_tokens` maps to
  `max_tokens`; `enable_thinking` maps to
  `chat_template_kwargs: {"enable_thinking": true}`; and `stream: false` is
  explicit. The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` gains no request field: the
  OpenAI-compatible protocol cannot carry or prove a weights revision, so
  binding the configured served model to exactly that checkpoint is a
  deployment obligation, while the domain contracts keep the identity closed.
- **Response admission.** A completed exchange is admitted only when the
  status is 200, the body is one well-formed JSON object, the response
  `model` equals the configured served-model identifier exactly, exactly one
  choice is present, its message role is `assistant`, and its
  `finish_reason` is `stop` or `length`. Admitted string content becomes the
  verbatim `output_text`; absent or null content becomes `None`, preserving
  the executor's ownership of the missing-, invalid-, and empty-output
  judgments. Every other response shape is a protocol breach and fails
  sanitized. The adapter returns the exact supplied specification object.
- **Evidence capture.** Each invocation captures the four runtime-observation
  evidence unions from the admitted response. Runtime evidence carries the
  closed protocol and `vllm` identity constants with available version
  evidence only for a response `system_fingerprint` exactly matching
  `vllm-<version>-<hex>`, and `unavailable_from_api` otherwise. Elapsed-time
  evidence is available caller-observed monotonic milliseconds, floor of one
  monotonic-clock reading immediately before the request is issued to one
  immediately after the complete body is received. Token-count evidence is
  available only for a complete internally consistent `usage` triple of
  non-negative integers whose total equals prompt plus generated and whose
  generated count respects the closed generation bound; anything else is
  `unavailable_from_api`, never a local estimate. Termination evidence is the
  admitted finish reason with explicitly null stop detail. An invocation that
  raises — transport failure, timeout, or protocol breach — captures the
  closed failed-attempt quartet: every union unavailable with
  `unavailable_due_to_failed_attempt`.
- **Evidence exposure.** The adapter exposes one frozen
  `UserPromptOnlyRunnerInvocationEvidence` record carrying exactly the four
  unions, through one single-invocation slot: every `invoke` overwrites the
  slot whether it returns or raises, and `take_invocation_evidence()` returns
  the record exactly once and empties the slot, failing closed when the slot
  is empty. The port signature is unchanged; the slot is adapter-owned, not
  seam-declared. The adapter is not safe for concurrent invocation; the
  sequential invoke-then-take discipline belongs to the future orchestration
  slice.
- **Sanitized failure discipline.** The adapter module declares one closed
  argument-free `UserPromptOnlyRunnerInvocationError`. Every transport,
  timeout, decoding, and admission failure is caught and re-raised as that
  bare marker, so no endpoint, host, status, or exception text can propagate;
  the executor maps it to the closed `runner_exception` failure. The adapter
  never returns `None` output to signal a failure it detected as a breach.
- **Transport seam for tests.** Request construction and response admission
  are pure; the single blocking exchange goes through one injectable
  transport callable whose production default is built on the standard
  library. The test suite exercises the adapter only through in-memory
  transport doubles and performs no real network access.

## Constraints

- The runner port, executor, invocation-result, execution-attempt,
  runtime-observation, trace, and storage contracts remain unchanged; this
  decision only supplies the production side of the existing seam.
- The immutable `unsloth/Qwen3.8-27B-NVFP4` revision
  `7d6f8d4d72f56b92b3cdbf22f156b90e1bab0108` weights identity remains fixed
  by the closed domain contracts; the adapter adds no request field, API
  verification, or configuration representation of it beyond the deployment
  obligation stated above.
- The request-field set and admission checks are closed; further fields or
  checks join only through a new decision.
- The marker exception is the only adapter-declared exception type, and the
  evidence record and slot semantics are the only evidence channel; no
  logging, persistence, retry, recovery, report, or CLI authority exists.
- Tokenizer identity remains `unavailable_from_api`; the Qwen3.5 estimator
  contracts are untouched.
- This decision adds no code: the adapter, its configuration record,
  evidence record, marker, transport seam, and tests are the next slice;
  suite orchestration, run-ID coordination, YAML and CLI wiring,
  authentication, timestamps, lifecycle, retention, report, and CLI behavior
  remain future slices.

## Consequences

Positive:

- the four runtime-observation evidence unions gain their single production
  source, captured at the only place they are observable and consumable by
  the existing observation contract without any seam change
- the executor's closed failure vocabulary stays authoritative: the adapter
  judges only protocol shape, never output presence or emptiness
- greedy decoding, the token bound, thinking, and the absent system prompt
  map onto the request by fixed rule, so two deployments of the pinned
  checkpoint receive byte-identical generation parameters
- sanitized closure holds end to end: no transport or host detail can reach
  invocation results, observations, or stored traces

Negative:

- the single-slot evidence channel is stateful and sequential by design; the
  future orchestration slice must take evidence after every invocation and
  must not interleave invocations
- the weights revision cannot be verified over the OpenAI-compatible
  protocol, so a misconfigured deployment serving other weights under the
  configured name is undetectable at this seam
- a raising invocation records no elapsed time even when it was measurable,
  because the closed unavailable reasons leave no partial-evidence middle
  ground
- the production urllib transport itself is exercised only indirectly, since
  the suite forbids real network access
