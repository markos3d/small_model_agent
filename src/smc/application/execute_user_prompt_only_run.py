"""Execute one canonical user-prompt-only run through an injected runner."""

from __future__ import annotations

from smc.application.ports.user_prompt_only_runner import (
    UserPromptOnlyRunnerPort,
    UserPromptOnlyRunnerResponse,
)
from smc.application.prepare_user_prompt_only_run_specification import (
    UserPromptOnlyRunSpecificationResult,
)
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationFailure
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationFailure,
)
from smc.domain.user_prompt_only_invocation_result import (
    CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationFailureReason,
    UserPromptOnlyInvocationOutcome,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    UserPromptOnlyRunSpecificationFailure,
    UserPromptOnlyRunSpecificationSuccess,
)

type UserPromptOnlyInvocationResult = (
    UserPromptOnlyInvocationSuccess
    | UserPromptOnlyInvocationFailure
    | UserPromptOnlyRunSpecificationFailure
    | UserPromptOnlyBaselineInputPreparationFailure
    | BenchmarkTaskPreparationFailure
    | BenchmarkSuiteJsonDecodingFailure
)


class UserPromptOnlyRunExecutor:
    """Invoke one runner once or return closed, source-preserving evidence."""

    def __init__(self, runner: UserPromptOnlyRunnerPort) -> None:
        self._runner = runner

    def execute(
        self,
        run_specification: UserPromptOnlyRunSpecificationResult,
    ) -> UserPromptOnlyInvocationResult:
        if not isinstance(run_specification, UserPromptOnlyRunSpecificationSuccess):
            return run_specification

        try:
            response = self._runner.invoke(run_specification)
        except Exception:
            return _failure(
                run_specification,
                UserPromptOnlyInvocationFailureReason.RUNNER_EXCEPTION,
            )

        failure_reason = _validate_response(response, run_specification)
        if failure_reason is not None:
            return _failure(run_specification, failure_reason)

        assert isinstance(response.output_text, str) and response.output_text
        return UserPromptOnlyInvocationSuccess(
            format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
            outcome=UserPromptOnlyInvocationOutcome.SUCCEEDED,
            source_run_specification=run_specification,
            output_text=response.output_text,
        )


def _validate_response(
    response: UserPromptOnlyRunnerResponse,
    run_specification: UserPromptOnlyRunSpecificationSuccess,
) -> UserPromptOnlyInvocationFailureReason | None:
    if response.source_run_specification is not run_specification:
        return UserPromptOnlyInvocationFailureReason.INCONSISTENT_RUN_SPECIFICATION
    if response.output_text is None:
        return UserPromptOnlyInvocationFailureReason.MISSING_OUTPUT
    if not isinstance(response.output_text, str):
        return UserPromptOnlyInvocationFailureReason.INVALID_OUTPUT
    if not response.output_text:
        return UserPromptOnlyInvocationFailureReason.EMPTY_OUTPUT
    return None


def _failure(
    source: UserPromptOnlyRunSpecificationSuccess,
    reason: UserPromptOnlyInvocationFailureReason,
) -> UserPromptOnlyInvocationFailure:
    return UserPromptOnlyInvocationFailure(
        format_identity=CANONICAL_USER_PROMPT_ONLY_INVOCATION_RESULT_V1,
        outcome=UserPromptOnlyInvocationOutcome.FAILED,
        reason=reason,
        source_run_specification=source,
    )
