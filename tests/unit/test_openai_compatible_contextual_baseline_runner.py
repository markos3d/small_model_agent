from __future__ import annotations

import json
from pathlib import Path

import pytest

from smc.adapters.runners.openai_compatible_contextual_baseline_runner import (
    ContextualBaselineRunnerInvocationError,
    OpenAiCompatibleContextualBaselineRunner,
)
from smc.application.prepare_contextual_baseline_run_specification import (
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from smc.domain.user_prompt_only_runtime_observation import (
    AvailableElapsedTimeEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    RuntimeVersionUnavailableReason,
    UnavailableRuntimeVersionEvidence,
)
from tests.unit.test_openai_compatible_user_prompt_only_runner import (
    SERVED_MODEL_ID,
    RecordingTransport,
    _completion_document,
    _configuration,
    _response,
)
from tests.unit.test_prepare_contextual_baseline_run_specification import _agents


def _run_specification(tmp_path: Path) -> ContextualBaselineRunSpecificationSuccess:
    result = DeterministicContextualBaselineRunSpecificationPreparer().prepare(
        _agents(tmp_path),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(result, ContextualBaselineRunSpecificationSuccess)
    return result


def test_maps_exact_system_then_user_messages_and_closed_generation_fields(
    tmp_path: Path,
) -> None:
    specification = _run_specification(tmp_path)
    transport = RecordingTransport(_response(_completion_document()))
    runner = OpenAiCompatibleContextualBaselineRunner(_configuration(), transport)

    runner.invoke(specification)

    assert len(transport.calls) == 1
    _, body, timeout_ms = transport.calls[0]
    assert timeout_ms == 60_000
    assert json.loads(body) == {
        "model": SERVED_MODEL_ID,
        "messages": [
            {"role": "system", "content": specification.messages[0].content},
            {"role": "user", "content": specification.messages[1].content},
        ],
        "temperature": 0,
        "max_tokens": 32_768,
        "chat_template_kwargs": {"enable_thinking": True},
        "stream": False,
    }


def test_returns_exact_source_output_and_take_once_evidence(tmp_path: Path) -> None:
    specification = _run_specification(tmp_path)
    runner = OpenAiCompatibleContextualBaselineRunner(
        _configuration(), RecordingTransport(_response(_completion_document()))
    )

    response = runner.invoke(specification)
    evidence = runner.take_invocation_evidence()

    assert response.source_run_specification is specification
    assert response.output_text == "A deterministic answer.\n"
    assert isinstance(evidence.elapsed_time_evidence, AvailableElapsedTimeEvidence)
    assert isinstance(evidence.token_count_evidence, AvailableTokenCountEvidence)
    assert isinstance(evidence.termination_evidence, AvailableTerminationEvidence)
    with pytest.raises(ValueError):
        runner.take_invocation_evidence()


def test_protocol_breach_is_sanitized_and_captures_failed_evidence(tmp_path: Path) -> None:
    runner = OpenAiCompatibleContextualBaselineRunner(
        _configuration(), RecordingTransport(_response(_completion_document(model="wrong")))
    )

    with pytest.raises(ContextualBaselineRunnerInvocationError) as captured:
        runner.invoke(_run_specification(tmp_path))

    assert captured.value.args == ()
    evidence = runner.take_invocation_evidence()
    version = evidence.runtime_evidence.version_evidence
    assert isinstance(version, UnavailableRuntimeVersionEvidence)
    assert version.reason is RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT


def test_every_invocation_overwrites_untaken_evidence(tmp_path: Path) -> None:
    transport = RecordingTransport(_response(_completion_document()))
    runner = OpenAiCompatibleContextualBaselineRunner(_configuration(), transport)
    specification = _run_specification(tmp_path)

    runner.invoke(specification)
    runner.invoke(specification)

    assert len(transport.calls) == 2
    runner.take_invocation_evidence()
    with pytest.raises(ValueError):
        runner.take_invocation_evidence()
