"""Production OpenAI-compatible adapter for the user-prompt-only runner port."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from http.client import HTTPMessage
from re import fullmatch
from typing import IO

from pydantic import BaseModel, ConfigDict, Field, InstanceOf

from smc.application.ports.user_prompt_only_runner import UserPromptOnlyRunnerResponse
from smc.domain.user_prompt_only_run_specification import (
    UserPromptOnlyRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    SIGNED_64_BIT_MAX,
    AvailableElapsedTimeEvidence,
    AvailableRuntimeVersionEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    ElapsedTimeClockSemantics,
    ElapsedTimeUnavailableReason,
    ElapsedTimeUnit,
    EvidenceAvailability,
    FinishReason,
    OpenAiCompatibleApiProtocol,
    OpenAiCompatibleRuntimeEvidence,
    ReportedRuntimeIdentity,
    RuntimeVersionUnavailableReason,
    TerminationUnavailableReason,
    TokenCountSource,
    TokenCountsUnavailableReason,
    TokenizerIdentityEvidence,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
)

CHAT_COMPLETIONS_PATH = "/v1/chat/completions"
_BASE_URL_PATTERN = r"^https?://[^/?#\s]+(/[^/?#\s]+)*$"
_SYSTEM_FINGERPRINT_PATTERN = r"vllm-([0-9]+\.[0-9]+\.[0-9]+)-[0-9a-f]{7,40}"


class OpenAiCompatibleRunnerEndpointConfiguration(BaseModel):
    """Explicitly supplied endpoint identity, served model, and timeout bound."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    base_url: str = Field(pattern=_BASE_URL_PATTERN, strict=True)
    served_model_id: str = Field(min_length=1, strict=True)
    request_timeout_ms: int = Field(gt=0, strict=True)


class UserPromptOnlyRunnerInvocationError(Exception):
    """Closed argument-free sanitized failure raised for every invocation breach."""


class UserPromptOnlyRunnerInvocationEvidence(BaseModel):
    """The four runtime-observation evidence unions captured by one invocation."""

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


@dataclass(frozen=True)
class HttpTransportResponse:
    """One complete HTTP status and body returned by the transport callable."""

    status_code: int
    body: bytes


type UserPromptOnlyRunnerTransport = Callable[[str, bytes, int], HttpTransportResponse]


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> urllib.request.Request | None:
        return None


_OPENER = urllib.request.build_opener(_NoRedirectHandler())


def send_with_urllib(url: str, body: bytes, timeout_ms: int) -> HttpTransportResponse:
    """Issue exactly one blocking POST without following redirects."""

    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with _OPENER.open(request, timeout=timeout_ms / 1000.0) as response:
            return HttpTransportResponse(status_code=response.status, body=response.read())
    except urllib.error.HTTPError as error:
        try:
            return HttpTransportResponse(status_code=error.code, body=error.read())
        finally:
            error.close()


class OpenAiCompatibleUserPromptOnlyRunner:
    """Invoke the configured endpoint exactly once per canonical run specification."""

    def __init__(
        self,
        configuration: OpenAiCompatibleRunnerEndpointConfiguration,
        transport: UserPromptOnlyRunnerTransport = send_with_urllib,
    ) -> None:
        self._configuration = configuration
        self._transport = transport
        self._invocation_evidence: UserPromptOnlyRunnerInvocationEvidence | None = None

    def invoke(
        self,
        run_specification: UserPromptOnlyRunSpecificationSuccess,
    ) -> UserPromptOnlyRunnerResponse:
        try:
            url = self._configuration.base_url + CHAT_COMPLETIONS_PATH
            request_body = _build_request_body(
                self._configuration.served_model_id,
                run_specification,
            )
            started = time.monotonic_ns()
            transport_response = self._transport(
                url,
                request_body,
                self._configuration.request_timeout_ms,
            )
            elapsed_time_ms = (time.monotonic_ns() - started) // 1_000_000
            admitted = _admit_response(
                transport_response,
                self._configuration.served_model_id,
                run_specification.runner_configuration.generation.max_new_tokens,
            )
        except Exception:
            self._invocation_evidence = _failed_attempt_evidence()
            raise UserPromptOnlyRunnerInvocationError() from None
        self._invocation_evidence = UserPromptOnlyRunnerInvocationEvidence(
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
        return UserPromptOnlyRunnerResponse(
            source_run_specification=run_specification,
            output_text=admitted.output_text,
        )

    def take_invocation_evidence(self) -> UserPromptOnlyRunnerInvocationEvidence:
        evidence = self._invocation_evidence
        if evidence is None:
            raise ValueError("no runner invocation evidence is available to take")
        self._invocation_evidence = None
        return evidence


@dataclass(frozen=True)
class _AdmittedCompletion:
    output_text: str | None
    runtime_evidence: OpenAiCompatibleRuntimeEvidence
    token_count_evidence: AvailableTokenCountEvidence | UnavailableTokenCountEvidence
    termination_evidence: AvailableTerminationEvidence


def _build_request_body(
    served_model_id: str,
    run_specification: UserPromptOnlyRunSpecificationSuccess,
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


def _admit_response(
    response: HttpTransportResponse,
    served_model_id: str,
    generated_token_bound: int,
) -> _AdmittedCompletion:
    if response.status_code != 200:
        raise ValueError("response status is not 200")
    document = json.loads(response.body.decode("utf-8"))
    if not isinstance(document, dict):
        raise ValueError("response body is not one JSON object")
    if document.get("model") != served_model_id:
        raise ValueError("response model does not echo the served model identifier")
    choices = document.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ValueError("response does not carry exactly one choice")
    choice = choices[0]
    message = choice.get("message")
    if not isinstance(message, dict) or message.get("role") != "assistant":
        raise ValueError("response choice does not carry one assistant message")
    finish_reason = choice.get("finish_reason")
    if finish_reason not in (FinishReason.STOP.value, FinishReason.LENGTH.value):
        raise ValueError("response finish reason is outside the closed set")
    content = message.get("content")
    if content is not None and not isinstance(content, str):
        raise ValueError("response message content is neither text nor absent")
    return _AdmittedCompletion(
        output_text=content,
        runtime_evidence=_runtime_evidence(document.get("system_fingerprint")),
        token_count_evidence=_token_count_evidence(document.get("usage"), generated_token_bound),
        termination_evidence=AvailableTerminationEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            finish_reason=FinishReason(finish_reason),
            stop_reason=None,
        ),
    )


def _runtime_evidence(system_fingerprint: object) -> OpenAiCompatibleRuntimeEvidence:
    version_evidence: AvailableRuntimeVersionEvidence | UnavailableRuntimeVersionEvidence
    matched = (
        fullmatch(_SYSTEM_FINGERPRINT_PATTERN, system_fingerprint)
        if isinstance(system_fingerprint, str)
        else None
    )
    if matched is None or not isinstance(system_fingerprint, str):
        version_evidence = UnavailableRuntimeVersionEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            reason=RuntimeVersionUnavailableReason.UNAVAILABLE_FROM_API,
        )
    else:
        version_evidence = AvailableRuntimeVersionEvidence(
            availability=EvidenceAvailability.AVAILABLE,
            runtime_version=matched.group(1),
            system_fingerprint=system_fingerprint,
        )
    return OpenAiCompatibleRuntimeEvidence(
        api_protocol=OpenAiCompatibleApiProtocol.OPENAI_COMPATIBLE,
        reported_runtime_identity=ReportedRuntimeIdentity.VLLM,
        version_evidence=version_evidence,
    )


def _token_count_evidence(
    usage: object,
    generated_token_bound: int,
) -> AvailableTokenCountEvidence | UnavailableTokenCountEvidence:
    if isinstance(usage, dict):
        prompt_token_count = usage.get("prompt_tokens")
        generated_token_count = usage.get("completion_tokens")
        total_token_count = usage.get("total_tokens")
        if (
            type(prompt_token_count) is int
            and type(generated_token_count) is int
            and type(total_token_count) is int
            and 0 <= prompt_token_count <= SIGNED_64_BIT_MAX
            and 0 <= generated_token_count <= SIGNED_64_BIT_MAX
            and 0 <= total_token_count <= SIGNED_64_BIT_MAX
            and total_token_count == prompt_token_count + generated_token_count
            and generated_token_count <= generated_token_bound
        ):
            return AvailableTokenCountEvidence(
                availability=EvidenceAvailability.AVAILABLE,
                source=TokenCountSource.OPENAI_COMPATIBLE_API_USAGE,
                tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
                prompt_token_count=prompt_token_count,
                generated_token_count=generated_token_count,
                total_token_count=total_token_count,
            )
    return UnavailableTokenCountEvidence(
        availability=EvidenceAvailability.UNAVAILABLE,
        tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
        reason=TokenCountsUnavailableReason.UNAVAILABLE_FROM_API,
    )


def _failed_attempt_evidence() -> UserPromptOnlyRunnerInvocationEvidence:
    return UserPromptOnlyRunnerInvocationEvidence(
        runtime_evidence=OpenAiCompatibleRuntimeEvidence(
            api_protocol=OpenAiCompatibleApiProtocol.OPENAI_COMPATIBLE,
            reported_runtime_identity=ReportedRuntimeIdentity.VLLM,
            version_evidence=UnavailableRuntimeVersionEvidence(
                availability=EvidenceAvailability.UNAVAILABLE,
                reason=RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
            ),
        ),
        elapsed_time_evidence=UnavailableElapsedTimeEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            reason=ElapsedTimeUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
        token_count_evidence=UnavailableTokenCountEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            tokenizer_identity=TokenizerIdentityEvidence.UNAVAILABLE_FROM_API,
            reason=TokenCountsUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
        termination_evidence=UnavailableTerminationEvidence(
            availability=EvidenceAvailability.UNAVAILABLE,
            reason=TerminationUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
        ),
    )
