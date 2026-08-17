from __future__ import annotations

import json
from typing import Any

import pytest
from pydantic import ValidationError

from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    CHAT_COMPLETIONS_PATH,
    HttpTransportResponse,
    OpenAiCompatibleRunnerEndpointConfiguration,
    OpenAiCompatibleUserPromptOnlyRunner,
    UserPromptOnlyRunnerInvocationError,
    UserPromptOnlyRunnerInvocationEvidence,
)
from smc.application.execute_user_prompt_only_run import UserPromptOnlyRunExecutor
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.domain.user_prompt_only_execution_attempt_set import (
    UserPromptOnlyTaskExecutionAttempt,
)
from smc.domain.user_prompt_only_invocation_result import (
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
    AvailableElapsedTimeEvidence,
    AvailableRuntimeVersionEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    ElapsedTimeUnavailableReason,
    FinishReason,
    OpenAiCompatibleApiProtocol,
    ReportedRuntimeIdentity,
    RuntimeVersionUnavailableReason,
    TerminationUnavailableReason,
    TokenCountsUnavailableReason,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
    UserPromptOnlyRuntimeObservation,
)
from tests.unit.test_prepare_user_prompt_only_run_specification import _baseline_input

SERVED_MODEL_ID = "unsloth/Qwen3.8-27B-NVFP4"


def _configuration() -> OpenAiCompatibleRunnerEndpointConfiguration:
    return OpenAiCompatibleRunnerEndpointConfiguration(
        base_url="http://localhost:8000",
        served_model_id=SERVED_MODEL_ID,
        request_timeout_ms=60_000,
    )


def _run_specification() -> UserPromptOnlyRunSpecificationSuccess:
    result = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
        _baseline_input(),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(result, UserPromptOnlyRunSpecificationSuccess)
    return result


class RecordingTransport:
    def __init__(
        self,
        response: HttpTransportResponse | None = None,
        exception: Exception | None = None,
    ) -> None:
        self._response = response
        self._exception = exception
        self.calls: list[tuple[str, bytes, int]] = []

    def __call__(self, url: str, body: bytes, timeout_ms: int) -> HttpTransportResponse:
        self.calls.append((url, body, timeout_ms))
        if self._exception is not None:
            raise self._exception
        assert self._response is not None
        return self._response


def _completion_document(**overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "model": SERVED_MODEL_ID,
        "system_fingerprint": "vllm-0.11.0-1a2b3c4",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": "A deterministic answer.\n"},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 42, "completion_tokens": 7, "total_tokens": 49},
    }
    document.update(overrides)
    return document


def _response(document: dict[str, Any], status_code: int = 200) -> HttpTransportResponse:
    return HttpTransportResponse(
        status_code=status_code,
        body=json.dumps(document).encode("utf-8"),
    )


def _assert_failed_attempt_quartet(evidence: UserPromptOnlyRunnerInvocationEvidence) -> None:
    version_evidence = evidence.runtime_evidence.version_evidence
    assert isinstance(version_evidence, UnavailableRuntimeVersionEvidence)
    assert version_evidence.reason is (
        RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT
    )
    assert isinstance(evidence.elapsed_time_evidence, UnavailableElapsedTimeEvidence)
    assert evidence.elapsed_time_evidence.reason is (
        ElapsedTimeUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT
    )
    assert isinstance(evidence.token_count_evidence, UnavailableTokenCountEvidence)
    assert evidence.token_count_evidence.reason is (
        TokenCountsUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT
    )
    assert isinstance(evidence.termination_evidence, UnavailableTerminationEvidence)
    assert evidence.termination_evidence.reason is (
        TerminationUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT
    )


def test_sends_exactly_one_closed_request_to_the_fixed_path() -> None:
    run_specification = _run_specification()
    transport = RecordingTransport(_response(_completion_document()))
    runner = OpenAiCompatibleUserPromptOnlyRunner(_configuration(), transport)

    runner.invoke(run_specification)

    assert len(transport.calls) == 1
    url, body, timeout_ms = transport.calls[0]
    assert url == "http://localhost:8000" + CHAT_COMPLETIONS_PATH
    assert timeout_ms == 60_000
    assert json.loads(body.decode("utf-8")) == {
        "model": SERVED_MODEL_ID,
        "messages": [
            {
                "role": "user",
                "content": run_specification.source_preparation.baseline_input,
            }
        ],
        "temperature": 0,
        "max_tokens": 32_768,
        "chat_template_kwargs": {"enable_thinking": True},
        "stream": False,
    }


def test_returns_verbatim_output_and_captures_available_evidence() -> None:
    run_specification = _run_specification()
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(_response(_completion_document())),
    )

    response = runner.invoke(run_specification)

    assert response.source_run_specification is run_specification
    assert response.output_text == "A deterministic answer.\n"

    evidence = runner.take_invocation_evidence()
    runtime_evidence = evidence.runtime_evidence
    assert runtime_evidence.api_protocol is OpenAiCompatibleApiProtocol.OPENAI_COMPATIBLE
    assert runtime_evidence.reported_runtime_identity is ReportedRuntimeIdentity.VLLM
    version_evidence = runtime_evidence.version_evidence
    assert isinstance(version_evidence, AvailableRuntimeVersionEvidence)
    assert version_evidence.runtime_version == "0.11.0"
    assert version_evidence.system_fingerprint == "vllm-0.11.0-1a2b3c4"
    assert isinstance(evidence.elapsed_time_evidence, AvailableElapsedTimeEvidence)
    assert evidence.elapsed_time_evidence.elapsed_time_ms >= 0
    assert isinstance(evidence.token_count_evidence, AvailableTokenCountEvidence)
    assert evidence.token_count_evidence.prompt_token_count == 42
    assert evidence.token_count_evidence.generated_token_count == 7
    assert evidence.token_count_evidence.total_token_count == 49
    assert isinstance(evidence.termination_evidence, AvailableTerminationEvidence)
    assert evidence.termination_evidence.finish_reason is FinishReason.STOP
    assert evidence.termination_evidence.stop_reason is None


def test_admits_the_length_finish_reason() -> None:
    document = _completion_document()
    document["choices"][0]["finish_reason"] = "length"
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(_response(document)),
    )

    response = runner.invoke(_run_specification())

    assert response.output_text == "A deterministic answer.\n"
    evidence = runner.take_invocation_evidence()
    assert isinstance(evidence.termination_evidence, AvailableTerminationEvidence)
    assert evidence.termination_evidence.finish_reason is FinishReason.LENGTH


@pytest.mark.parametrize("content", (None, "absent"))
def test_absent_or_null_content_becomes_missing_output_for_the_executor(content: object) -> None:
    document = _completion_document()
    if content == "absent":
        del document["choices"][0]["message"]["content"]
    else:
        document["choices"][0]["message"]["content"] = content
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(_response(document)),
    )

    result = UserPromptOnlyRunExecutor(runner).execute(_run_specification())

    assert isinstance(result, UserPromptOnlyInvocationFailure)
    assert result.reason is UserPromptOnlyInvocationFailureReason.MISSING_OUTPUT
    evidence = runner.take_invocation_evidence()
    assert isinstance(evidence.elapsed_time_evidence, AvailableElapsedTimeEvidence)
    assert isinstance(evidence.termination_evidence, AvailableTerminationEvidence)


def test_empty_content_becomes_empty_output_while_evidence_stays_available() -> None:
    document = _completion_document()
    document["choices"][0]["message"]["content"] = ""
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(_response(document)),
    )

    result = UserPromptOnlyRunExecutor(runner).execute(_run_specification())

    assert isinstance(result, UserPromptOnlyInvocationFailure)
    assert result.reason is UserPromptOnlyInvocationFailureReason.EMPTY_OUTPUT
    evidence = runner.take_invocation_evidence()
    assert isinstance(evidence.token_count_evidence, AvailableTokenCountEvidence)


def _breach_responses() -> tuple[tuple[str, HttpTransportResponse], ...]:
    wrong_model = _completion_document(model="another-model")
    two_choices = _completion_document()
    two_choices["choices"] = [two_choices["choices"][0], dict(two_choices["choices"][0])]
    no_choices = _completion_document(choices=[])
    wrong_role = _completion_document()
    wrong_role["choices"][0]["message"]["role"] = "system"
    unknown_finish = _completion_document()
    unknown_finish["choices"][0]["finish_reason"] = "content_filter"
    non_text_content = _completion_document()
    non_text_content["choices"][0]["message"]["content"] = 42
    return (
        ("non-200 status", _response(_completion_document(), status_code=500)),
        ("malformed json", HttpTransportResponse(status_code=200, body=b"{not json")),
        ("malformed utf-8", HttpTransportResponse(status_code=200, body=b"\xff\xfe")),
        ("non-object body", HttpTransportResponse(status_code=200, body=b"[]")),
        ("wrong model echo", _response(wrong_model)),
        ("no choices", _response(no_choices)),
        ("two choices", _response(two_choices)),
        ("wrong message role", _response(wrong_role)),
        ("unknown finish reason", _response(unknown_finish)),
        ("non-text content", _response(non_text_content)),
    )


@pytest.mark.parametrize(
    ("label", "transport_response"),
    _breach_responses(),
    ids=[label for label, _ in _breach_responses()],
)
def test_protocol_breaches_raise_the_bare_marker_and_record_the_failed_quartet(
    label: str,
    transport_response: HttpTransportResponse,
) -> None:
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(transport_response),
    )

    with pytest.raises(UserPromptOnlyRunnerInvocationError) as error_info:
        runner.invoke(_run_specification())

    assert error_info.value.args == ()
    assert error_info.value.__cause__ is None
    _assert_failed_attempt_quartet(runner.take_invocation_evidence())


def test_transport_failures_raise_the_bare_marker_without_detail() -> None:
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(exception=TimeoutError("secret-host refused")),
    )

    with pytest.raises(UserPromptOnlyRunnerInvocationError) as error_info:
        runner.invoke(_run_specification())

    assert error_info.value.args == ()
    assert error_info.value.__cause__ is None
    assert error_info.value.__suppress_context__ is True
    assert "secret-host" not in repr(error_info.value)
    _assert_failed_attempt_quartet(runner.take_invocation_evidence())


def test_executor_maps_the_marker_to_the_closed_runner_exception_reason() -> None:
    run_specification = _run_specification()
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(exception=ConnectionError("unreachable")),
    )

    result = UserPromptOnlyRunExecutor(runner).execute(run_specification)

    assert isinstance(result, UserPromptOnlyInvocationFailure)
    assert result.reason is UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION
    assert result.source_run_specification is run_specification


@pytest.mark.parametrize(
    "system_fingerprint",
    (None, "absent", 7, "0.11.0", "vllm-0.11.0", "vllm-0.11.0-XYZ", "other-0.11.0-abc1234"),
)
def test_unusable_system_fingerprints_become_unavailable_from_api(
    system_fingerprint: object,
) -> None:
    document = _completion_document()
    if system_fingerprint == "absent":
        del document["system_fingerprint"]
    else:
        document["system_fingerprint"] = system_fingerprint
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(_response(document)),
    )

    runner.invoke(_run_specification())

    version_evidence = runner.take_invocation_evidence().runtime_evidence.version_evidence
    assert isinstance(version_evidence, UnavailableRuntimeVersionEvidence)
    assert version_evidence.reason is RuntimeVersionUnavailableReason.UNAVAILABLE_FROM_API


@pytest.mark.parametrize(
    "usage",
    (
        None,
        "absent",
        {},
        {"prompt_tokens": 42, "completion_tokens": 7},
        {"prompt_tokens": 42, "completion_tokens": 7, "total_tokens": 50},
        {"prompt_tokens": 42.0, "completion_tokens": 7, "total_tokens": 49},
        {"prompt_tokens": True, "completion_tokens": 7, "total_tokens": 8},
        {"prompt_tokens": -1, "completion_tokens": 7, "total_tokens": 6},
        {"prompt_tokens": 42, "completion_tokens": 32_769, "total_tokens": 32_811},
    ),
)
def test_incomplete_or_inconsistent_usage_becomes_unavailable_from_api(usage: object) -> None:
    document = _completion_document()
    if usage == "absent":
        del document["usage"]
    else:
        document["usage"] = usage
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(_response(document)),
    )

    runner.invoke(_run_specification())

    token_count_evidence = runner.take_invocation_evidence().token_count_evidence
    assert isinstance(token_count_evidence, UnavailableTokenCountEvidence)
    assert token_count_evidence.reason is TokenCountsUnavailableReason.UNAVAILABLE_FROM_API


def test_evidence_is_taken_exactly_once_and_fails_closed_when_absent() -> None:
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(_response(_completion_document())),
    )
    with pytest.raises(ValueError, match="no runner invocation evidence"):
        runner.take_invocation_evidence()

    runner.invoke(_run_specification())
    first = runner.take_invocation_evidence()
    assert isinstance(first, UserPromptOnlyRunnerInvocationEvidence)
    with pytest.raises(ValueError, match="no runner invocation evidence"):
        runner.take_invocation_evidence()


def test_every_invoke_overwrites_the_untaken_evidence_slot() -> None:
    responses = iter(
        (
            _response(_completion_document()),
            _response(_completion_document(), status_code=500),
        )
    )

    def transport(url: str, body: bytes, timeout_ms: int) -> HttpTransportResponse:
        return next(responses)

    runner = OpenAiCompatibleUserPromptOnlyRunner(_configuration(), transport)
    runner.invoke(_run_specification())
    with pytest.raises(UserPromptOnlyRunnerInvocationError):
        runner.invoke(_run_specification())

    _assert_failed_attempt_quartet(runner.take_invocation_evidence())
    with pytest.raises(ValueError, match="no runner invocation evidence"):
        runner.take_invocation_evidence()


def test_captured_evidence_satisfies_the_canonical_runtime_observation() -> None:
    run_specification = _run_specification()
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(_response(_completion_document())),
    )
    result = UserPromptOnlyRunExecutor(runner).execute(run_specification)
    assert isinstance(result, UserPromptOnlyInvocationSuccess)
    evidence = runner.take_invocation_evidence()
    task_id = (
        result.source_run_specification.source_preparation.source_preparation.selected_task.task_id
    )
    attempt = UserPromptOnlyTaskExecutionAttempt(task_id=task_id, invocation_result=result)

    observation = UserPromptOnlyRuntimeObservation(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
        source_attempt=attempt,
        runtime_evidence=evidence.runtime_evidence,
        elapsed_time_evidence=evidence.elapsed_time_evidence,
        token_count_evidence=evidence.token_count_evidence,
        termination_evidence=evidence.termination_evidence,
    )

    assert observation.source_attempt is attempt
    assert observation.runtime_evidence is evidence.runtime_evidence


def test_failed_attempt_quartet_satisfies_the_canonical_runtime_observation() -> None:
    run_specification = _run_specification()
    runner = OpenAiCompatibleUserPromptOnlyRunner(
        _configuration(),
        RecordingTransport(exception=TimeoutError()),
    )
    result = UserPromptOnlyRunExecutor(runner).execute(run_specification)
    assert isinstance(result, UserPromptOnlyInvocationFailure)
    evidence = runner.take_invocation_evidence()
    task_id = (
        result.source_run_specification.source_preparation.source_preparation.selected_task.task_id
    )
    attempt = UserPromptOnlyTaskExecutionAttempt(task_id=task_id, invocation_result=result)

    observation = UserPromptOnlyRuntimeObservation(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_V1,
        source_attempt=attempt,
        runtime_evidence=evidence.runtime_evidence,
        elapsed_time_evidence=evidence.elapsed_time_evidence,
        token_count_evidence=evidence.token_count_evidence,
        termination_evidence=evidence.termination_evidence,
    )

    assert observation.source_attempt.invocation_result is result


@pytest.mark.parametrize(
    "changes",
    (
        {"base_url": "http://localhost:8000/"},
        {"base_url": "http://localhost:8000/v1?stream=false"},
        {"base_url": "http://localhost:8000#fragment"},
        {"base_url": "ftp://localhost:8000"},
        {"base_url": "localhost:8000"},
        {"served_model_id": ""},
        {"request_timeout_ms": 0},
        {"request_timeout_ms": -1},
    ),
)
def test_configuration_rejects_noncanonical_values(changes: dict[str, Any]) -> None:
    valid = {
        "base_url": "http://localhost:8000",
        "served_model_id": SERVED_MODEL_ID,
        "request_timeout_ms": 60_000,
    }
    with pytest.raises(ValidationError):
        OpenAiCompatibleRunnerEndpointConfiguration.model_validate({**valid, **changes})


def test_configuration_is_frozen_closed_and_accepts_a_path_without_trailing_slash() -> None:
    configuration = OpenAiCompatibleRunnerEndpointConfiguration(
        base_url="https://gpu-01.internal:8443/serving",
        served_model_id=SERVED_MODEL_ID,
        request_timeout_ms=1,
    )
    assert configuration.base_url == "https://gpu-01.internal:8443/serving"
    with pytest.raises(ValidationError):
        configuration.base_url = "http://other"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        OpenAiCompatibleRunnerEndpointConfiguration.model_validate(
            {
                "base_url": "http://localhost:8000",
                "served_model_id": SERVED_MODEL_ID,
                "request_timeout_ms": 1,
                "api_key": "rejected",
            }
        )
