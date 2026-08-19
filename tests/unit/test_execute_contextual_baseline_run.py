from __future__ import annotations

from pathlib import Path

import pytest

from smc.application.execute_contextual_baseline_run import ContextualBaselineRunExecutor
from smc.application.ports.contextual_baseline_runner import ContextualBaselineRunnerResponse
from smc.application.prepare_contextual_baseline_run_specification import (
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.domain.contextual_baseline_invocation_result import (
    CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1,
    ContextualBaselineInvocationFailure,
    ContextualBaselineInvocationFailureReason,
    ContextualBaselineInvocationSuccess,
)
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.unit.test_prepare_contextual_baseline_run_specification import _agents


class _TestRunner:
    def __init__(
        self,
        output: object = "answer",
        source: ContextualBaselineRunSpecificationSuccess | None = None,
        exception: Exception | None = None,
    ) -> None:
        self.output = output
        self.source = source
        self.exception = exception
        self.invocations: list[ContextualBaselineRunSpecificationSuccess] = []

    def invoke(
        self,
        specification: ContextualBaselineRunSpecificationSuccess,
    ) -> ContextualBaselineRunnerResponse:
        self.invocations.append(specification)
        if self.exception is not None:
            raise self.exception
        return ContextualBaselineRunnerResponse(
            self.source or specification,
            self.output,  # type: ignore[arg-type]
        )


def _specification(tmp_path: Path) -> ContextualBaselineRunSpecificationSuccess:
    result = DeterministicContextualBaselineRunSpecificationPreparer().prepare(
        _agents(tmp_path), QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION
    )
    assert isinstance(result, ContextualBaselineRunSpecificationSuccess)
    return result


def test_invokes_once_and_preserves_exact_contextual_source(tmp_path: Path) -> None:
    specification = _specification(tmp_path)
    runner = _TestRunner("exact output\n")

    result = ContextualBaselineRunExecutor(runner).execute(specification)

    assert isinstance(result, ContextualBaselineInvocationSuccess)
    assert result.format_identity is CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1
    assert result.source_run_specification is specification
    assert result.output_text == "exact output\n"
    assert runner.invocations == [specification]


@pytest.mark.parametrize(
    ("output", "reason"),
    (
        (None, ContextualBaselineInvocationFailureReason.MISSING_OUTPUT),
        (True, ContextualBaselineInvocationFailureReason.INVALID_OUTPUT),
        (42, ContextualBaselineInvocationFailureReason.INVALID_OUTPUT),
        ("", ContextualBaselineInvocationFailureReason.EMPTY_OUTPUT),
    ),
)
def test_closes_invalid_output_without_losing_source(
    tmp_path: Path,
    output: object,
    reason: ContextualBaselineInvocationFailureReason,
) -> None:
    specification = _specification(tmp_path)

    result = ContextualBaselineRunExecutor(_TestRunner(output)).execute(specification)

    assert isinstance(result, ContextualBaselineInvocationFailure)
    assert result.reason is reason
    assert result.source_run_specification is specification


def test_rejects_disconnected_source_and_sanitizes_exception(tmp_path: Path) -> None:
    specification = _specification(tmp_path)
    disconnected = specification.model_copy(deep=True)
    result = ContextualBaselineRunExecutor(_TestRunner(source=disconnected)).execute(specification)
    assert isinstance(result, ContextualBaselineInvocationFailure)
    assert result.reason is (
        ContextualBaselineInvocationFailureReason.INCONSISTENT_RUN_SPECIFICATION
    )

    result = ContextualBaselineRunExecutor(
        _TestRunner(exception=RuntimeError("host secret"))
    ).execute(specification)
    assert isinstance(result, ContextualBaselineInvocationFailure)
    assert result.reason is ContextualBaselineInvocationFailureReason.RUNNER_EXCEPTION
    assert "host secret" not in repr(result)


def test_upstream_failure_passes_through_without_runner_access(tmp_path: Path) -> None:
    baseline = _agents(tmp_path)
    unsupported = QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION.model_copy(
        update={
            "generation": (
                QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION.generation.model_copy(
                    update={"max_new_tokens": 1}
                )
            )
        }
    )
    failure = DeterministicContextualBaselineRunSpecificationPreparer().prepare(
        baseline, unsupported
    )
    runner = _TestRunner(exception=AssertionError("must not invoke"))

    result = ContextualBaselineRunExecutor(runner).execute(failure)

    assert result is failure
    assert runner.invocations == []
