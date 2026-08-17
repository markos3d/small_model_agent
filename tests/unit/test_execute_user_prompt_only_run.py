from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.execute_user_prompt_only_run import UserPromptOnlyRunExecutor
from smc.application.ports.user_prompt_only_runner import UserPromptOnlyRunnerResponse
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationFailure
from smc.domain.user_prompt_only_invocation_result import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationOutcome,
    UserPromptOnlyInvocationResultFormatIdentity,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    ModelCheckpointIdentity,
    UserPromptOnlyRunSpecificationFailure,
    UserPromptOnlyRunSpecificationSuccess,
)
from tests.unit.test_prepare_user_prompt_only_run_specification import (
    EXPECTED_DOCUMENT,
    _baseline_input,
    _load,
)


class DeterministicTestRunner:
    def __init__(
        self,
        output_text: object = "A deterministic answer.",
        *,
        response_source: UserPromptOnlyRunSpecificationSuccess | None = None,
        exception: Exception | None = None,
    ) -> None:
        self._output_text = output_text
        self._response_source = response_source
        self._exception = exception
        self.invocations: list[UserPromptOnlyRunSpecificationSuccess] = []

    def invoke(
        self,
        run_specification: UserPromptOnlyRunSpecificationSuccess,
    ) -> UserPromptOnlyRunnerResponse:
        self.invocations.append(run_specification)
        if self._exception is not None:
            raise self._exception
        return UserPromptOnlyRunnerResponse(
            source_run_specification=self._response_source or run_specification,
            output_text=self._output_text,  # type: ignore[arg-type]
        )


def _run_specification() -> UserPromptOnlyRunSpecificationSuccess:
    baseline_input = _baseline_input()
    result = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
        baseline_input,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(result, UserPromptOnlyRunSpecificationSuccess)
    return result


def test_executes_exact_run_specification_once_and_preserves_source_chain() -> None:
    run_specification = _run_specification()
    runner = DeterministicTestRunner("Exact generated text.\n")

    result = UserPromptOnlyRunExecutor(runner).execute(run_specification)

    assert isinstance(result, UserPromptOnlyInvocationSuccess)
    assert result.format_identity is CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1
    assert result.outcome is UserPromptOnlyInvocationOutcome.SUCCEEDED
    assert result.source_run_specification is run_specification
    assert result.source_run_specification.source_preparation is (
        run_specification.source_preparation
    )
    assert result.output_text == "Exact generated text.\n"
    assert runner.invocations == [run_specification]
    assert runner.invocations[0] is run_specification
    assert result.model_dump().keys() == {
        "format_identity",
        "outcome",
        "source_run_specification",
        "output_text",
    }


@pytest.mark.parametrize(
    ("output", "expected_reason"),
    (
        (None, UserPromptOnlyInvocationFailureReason.MISSING_OUTPUT),
        (True, UserPromptOnlyInvocationFailureReason.INVALID_OUTPUT),
        (42, UserPromptOnlyInvocationFailureReason.INVALID_OUTPUT),
        ("", UserPromptOnlyInvocationFailureReason.EMPTY_OUTPUT),
    ),
)
def test_returns_closed_invalid_output_failures(
    output: object,
    expected_reason: UserPromptOnlyInvocationFailureReason,
) -> None:
    run_specification = _run_specification()
    runner = DeterministicTestRunner(output)

    result = UserPromptOnlyRunExecutor(runner).execute(run_specification)

    assert isinstance(result, UserPromptOnlyInvocationFailure)
    assert result.reason is expected_reason
    assert result.source_run_specification is run_specification
    assert runner.invocations == [run_specification]


def test_rejects_disconnected_runner_source_evidence() -> None:
    run_specification = _run_specification()
    disconnected = run_specification.model_copy(deep=True)
    runner = DeterministicTestRunner(response_source=disconnected)

    result = UserPromptOnlyRunExecutor(runner).execute(run_specification)

    assert isinstance(result, UserPromptOnlyInvocationFailure)
    assert result.reason is UserPromptOnlyInvocationFailureReason.INCONSISTENT_RUN_SPECIFICATION
    assert result.source_run_specification is run_specification


def test_sanitizes_runner_exception_without_retaining_details() -> None:
    run_specification = _run_specification()
    runner = DeterministicTestRunner(exception=RuntimeError("host secret"))

    result = UserPromptOnlyRunExecutor(runner).execute(run_specification)

    assert isinstance(result, UserPromptOnlyInvocationFailure)
    assert result.reason is UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION
    assert result.source_run_specification is run_specification
    assert "host secret" not in repr(result)
    assert runner.invocations == [run_specification]


def test_all_upstream_failures_pass_through_without_runner_access(tmp_path: Path) -> None:
    class FailingOnAccessRunner:
        def invoke(
            self,
            run_specification: UserPromptOnlyRunSpecificationSuccess,
        ) -> UserPromptOnlyRunnerResponse:
            raise AssertionError("upstream failure must not invoke runner")

    unsupported_baseline = _baseline_input(BenchmarkBaselineIdentity.AGENTS_MD)
    unsupported_configuration = QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION.model_copy(
        update={
            "model_checkpoint": ModelCheckpointIdentity(
                repository_id="unsloth/Qwen3.8-27B-NVFP4",
                revision="0" * 40,
            )
        }
    )
    run_specification_failure = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
        _baseline_input(),
        unsupported_configuration,
    )
    assert isinstance(run_specification_failure, UserPromptOnlyRunSpecificationFailure)

    task_failure = DeterministicBenchmarkTaskPreparer().prepare(
        _load(),
        "missing-task",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    assert isinstance(task_failure, BenchmarkTaskPreparationFailure)

    noncanonical_path = tmp_path / "suite.json"
    noncanonical_path.write_bytes(EXPECTED_DOCUMENT.read_bytes().removesuffix(b"\n"))
    load_result = _load_noncanonical(noncanonical_path)
    decoder_failure = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        "customer-filtering",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    assert isinstance(decoder_failure, BenchmarkSuiteJsonDecodingFailure)

    executor = UserPromptOnlyRunExecutor(FailingOnAccessRunner())
    for failure in (
        unsupported_baseline,
        run_specification_failure,
        task_failure,
        decoder_failure,
    ):
        result = executor.execute(failure)  # type: ignore[arg-type]
        assert result is failure


def _load_noncanonical(path: Path) -> BenchmarkSuiteJsonLoadSuccess:
    from smc.adapters.filesystem.benchmark_suite_json_loader import (
        ExplicitPathBenchmarkSuiteJsonLoader,
    )

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(path)
    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    return result


def test_contracts_are_closed_immutable_strict_and_versioned() -> None:
    run_specification = _run_specification()
    response = UserPromptOnlyRunnerResponse(run_specification, "text")
    result = UserPromptOnlyRunExecutor(DeterministicTestRunner("text")).execute(run_specification)
    assert isinstance(result, UserPromptOnlyInvocationSuccess)

    assert tuple(UserPromptOnlyInvocationFailureReason) == (
        UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION,
        UserPromptOnlyInvocationFailureReason.INCONSISTENT_RUN_SPECIFICATION,
        UserPromptOnlyInvocationFailureReason.MISSING_OUTPUT,
        UserPromptOnlyInvocationFailureReason.INVALID_OUTPUT,
        UserPromptOnlyInvocationFailureReason.EMPTY_OUTPUT,
    )
    with pytest.raises(ValidationError):
        UserPromptOnlyInvocationResultFormatIdentity(name="Canonical", version=1)
    with pytest.raises(ValidationError):
        result.output_text = "changed"
    with pytest.raises(FrozenInstanceError):
        response.output_text = "changed"
    with pytest.raises(TypeError):
        UserPromptOnlyRunnerResponse(  # type: ignore[call-arg]
            source_run_specification=run_specification,
            output_text="text",
            unknown="rejected",
        )


@pytest.mark.parametrize(
    "changes",
    (
        {"format_identity": {"name": "canonical_user_prompt_only_invocation_result", "version": 2}},
        {"outcome": UserPromptOnlyInvocationOutcome.FAILED},
        {"output_text": ""},
    ),
)
def test_success_rejects_invalid_contract_evidence(changes: dict[str, Any]) -> None:
    run_specification = _run_specification()
    valid = {
        "format_identity": CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
        "outcome": UserPromptOnlyInvocationOutcome.SUCCEEDED,
        "source_run_specification": run_specification,
        "output_text": "text",
    }
    with pytest.raises(ValidationError):
        UserPromptOnlyInvocationSuccess.model_validate({**valid, **changes})
