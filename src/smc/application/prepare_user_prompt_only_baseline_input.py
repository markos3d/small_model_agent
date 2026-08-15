"""Prepare exactly one task prompt as a user-prompt-only baseline input."""

from __future__ import annotations

from smc.application.prepare_benchmark_task import BenchmarkTaskPreparationResult
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_task_preparation import (
    BenchmarkTaskPreparationFailure,
    BenchmarkTaskPreparationSuccess,
)
from smc.domain.user_prompt_only_baseline_input_preparation import (
    CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1,
    UserPromptOnlyBaselineInputPreparationFailure,
    UserPromptOnlyBaselineInputPreparationFailureReason,
    UserPromptOnlyBaselineInputPreparationOutcome,
    UserPromptOnlyBaselineInputPreparationSuccess,
)

type UserPromptOnlyBaselineInputPreparationResult = (
    UserPromptOnlyBaselineInputPreparationSuccess
    | UserPromptOnlyBaselineInputPreparationFailure
    | BenchmarkTaskPreparationFailure
    | BenchmarkSuiteJsonDecodingFailure
)


class DeterministicUserPromptOnlyBaselineInputPreparer:
    """Expose only the exact task prompt without adding runner configuration."""

    def prepare(
        self,
        preparation: BenchmarkTaskPreparationResult,
    ) -> UserPromptOnlyBaselineInputPreparationResult:
        if not isinstance(preparation, BenchmarkTaskPreparationSuccess):
            return preparation

        if preparation.baseline_identity is not BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
            return UserPromptOnlyBaselineInputPreparationFailure(
                format_identity=CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1,
                outcome=UserPromptOnlyBaselineInputPreparationOutcome.FAILED,
                reason=(
                    UserPromptOnlyBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY
                ),
                source_preparation=preparation,
            )

        return UserPromptOnlyBaselineInputPreparationSuccess(
            format_identity=CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1,
            outcome=UserPromptOnlyBaselineInputPreparationOutcome.SUCCEEDED,
            source_preparation=preparation,
            baseline_input=preparation.selected_task.prompt,
        )
