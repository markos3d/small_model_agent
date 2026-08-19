"""Production OpenAI-compatible adapter for contextual baseline runs."""

from __future__ import annotations

import json
import time

from pydantic import BaseModel, ConfigDict, InstanceOf

from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    CHAT_COMPLETIONS_PATH,
    OpenAiCompatibleRunnerEndpointConfiguration,
    UserPromptOnlyRunnerTransport,
    _admit_response,
    _failed_attempt_evidence,
    send_with_urllib,
)
from smc.application.ports.contextual_baseline_runner import ContextualBaselineRunnerResponse
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    AvailableElapsedTimeEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    ElapsedTimeClockSemantics,
    ElapsedTimeUnit,
    EvidenceAvailability,
    OpenAiCompatibleRuntimeEvidence,
    UnavailableElapsedTimeEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
)

type ContextualBaselineRunnerTransport = UserPromptOnlyRunnerTransport


class ContextualBaselineRunnerInvocationError(Exception):
    """Closed argument-free sanitized failure raised for every invocation breach."""


class ContextualBaselineRunnerInvocationEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    runtime_evidence: InstanceOf[OpenAiCompatibleRuntimeEvidence]
    elapsed_time_evidence: (
        InstanceOf[AvailableElapsedTimeEvidence] | InstanceOf[UnavailableElapsedTimeEvidence]
    )
    token_count_evidence: (
        InstanceOf[AvailableTokenCountEvidence] | InstanceOf[UnavailableTokenCountEvidence]
    )
    termination_evidence: (
        InstanceOf[AvailableTerminationEvidence] | InstanceOf[UnavailableTerminationEvidence]
    )


class OpenAiCompatibleContextualBaselineRunner:
    """Invoke one exact system-context and user-task specification."""

    def __init__(
        self,
        configuration: OpenAiCompatibleRunnerEndpointConfiguration,
        transport: ContextualBaselineRunnerTransport = send_with_urllib,
    ) -> None:
        self._configuration = configuration
        self._transport = transport
        self._invocation_evidence: ContextualBaselineRunnerInvocationEvidence | None = None

    def invoke(
        self,
        run_specification: ContextualBaselineRunSpecificationSuccess,
    ) -> ContextualBaselineRunnerResponse:
        try:
            request_body = _build_request_body(
                self._configuration.served_model_id,
                run_specification,
            )
            started = time.monotonic_ns()
            response = self._transport(
                self._configuration.base_url + CHAT_COMPLETIONS_PATH,
                request_body,
                self._configuration.request_timeout_ms,
            )
            elapsed_time_ms = (time.monotonic_ns() - started) // 1_000_000
            admitted = _admit_response(
                response,
                self._configuration.served_model_id,
                run_specification.runner_configuration.generation.max_new_tokens,
            )
        except Exception:
            failed = _failed_attempt_evidence()
            self._invocation_evidence = ContextualBaselineRunnerInvocationEvidence(
                runtime_evidence=failed.runtime_evidence,
                elapsed_time_evidence=failed.elapsed_time_evidence,
                token_count_evidence=failed.token_count_evidence,
                termination_evidence=failed.termination_evidence,
            )
            raise ContextualBaselineRunnerInvocationError() from None
        self._invocation_evidence = ContextualBaselineRunnerInvocationEvidence(
            runtime_evidence=admitted.runtime_evidence,
            elapsed_time_evidence=AvailableElapsedTimeEvidence(
                availability=EvidenceAvailability.AVAILABLE,
                clock_semantics=ElapsedTimeClockSemantics.CALLER_OBSERVED_MONOTONIC,
                unit=ElapsedTimeUnit.MILLISECONDS,
                elapsed_time_ms=elapsed_time_ms,
            ),
            token_count_evidence=admitted.token_count_evidence,
            termination_evidence=admitted.termination_evidence,
        )
        return ContextualBaselineRunnerResponse(
            source_run_specification=run_specification,
            output_text=admitted.output_text,
        )

    def take_invocation_evidence(self) -> ContextualBaselineRunnerInvocationEvidence:
        evidence = self._invocation_evidence
        if evidence is None:
            raise ValueError("no contextual runner invocation evidence is available to take")
        self._invocation_evidence = None
        return evidence


def _build_request_body(
    served_model_id: str,
    run_specification: ContextualBaselineRunSpecificationSuccess,
) -> bytes:
    generation = run_specification.runner_configuration.generation
    body = {
        "model": served_model_id,
        "messages": [
            {"role": message.role.value, "content": message.content}
            for message in run_specification.messages
        ],
        "temperature": 0,
        "max_tokens": generation.max_new_tokens,
        "chat_template_kwargs": {"enable_thinking": generation.enable_thinking},
        "stream": False,
    }
    return json.dumps(body).encode("utf-8")
