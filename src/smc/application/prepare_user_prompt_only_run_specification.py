"""Prepare one deterministic user-prompt-only model run specification."""

from __future__ import annotations

from smc.application.prepare_user_prompt_only_baseline_input import (
    UserPromptOnlyBaselineInputPreparationResult,
)
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationFailure
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationFailure,
    UserPromptOnlyBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1,
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    InvocationMessage,
    InvocationMessageRole,
    UserPromptOnlyExecutableRunnerConfiguration,
    UserPromptOnlyRunSpecificationFailure,
    UserPromptOnlyRunSpecificationFailureReason,
    UserPromptOnlyRunSpecificationOutcome,
    UserPromptOnlyRunSpecificationSuccess,
)

type UserPromptOnlyRunSpecificationResult = (
    UserPromptOnlyRunSpecificationSuccess
    | UserPromptOnlyRunSpecificationFailure
    | UserPromptOnlyBaselineInputPreparationFailure
    | BenchmarkTaskPreparationFailure
    | BenchmarkSuiteJsonDecodingFailure
)


class DeterministicUserPromptOnlyRunSpecificationPreparer:
    """Describe one future invocation without invoking a model or adapter."""

    def prepare(
        self,
        preparation: UserPromptOnlyBaselineInputPreparationResult,
        runner_configuration: UserPromptOnlyExecutableRunnerConfiguration,
    ) -> UserPromptOnlyRunSpecificationResult:
        if not isinstance(preparation, UserPromptOnlyBaselineInputPreparationSuccess):
            return preparation

        if runner_configuration != QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION:
            return UserPromptOnlyRunSpecificationFailure(
                format_identity=CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1,
                outcome=UserPromptOnlyRunSpecificationOutcome.FAILED,
                reason=UserPromptOnlyRunSpecificationFailureReason.UNSUPPORTED_CONFIGURATION,
                source_preparation=preparation,
                runner_configuration=runner_configuration,
            )

        return UserPromptOnlyRunSpecificationSuccess(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1,
            outcome=UserPromptOnlyRunSpecificationOutcome.SUCCEEDED,
            source_preparation=preparation,
            runner_configuration=runner_configuration,
            system_prompt=None,
            messages=(
                InvocationMessage(
                    role=InvocationMessageRole.USER,
                    content=preparation.baseline_input,
                ),
            ),
        )
