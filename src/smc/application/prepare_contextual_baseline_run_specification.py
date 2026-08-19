"""Prepare one B–D run specification without invoking a model or adapter."""

from __future__ import annotations

from smc.application.prepare_agents_md_baseline_input import (
    AgentsMdBaselineInputPreparationResult,
)
from smc.application.prepare_manual_files_baseline_input import (
    ManualFilesBaselineInputPreparationResult,
)
from smc.application.prepare_smc_context_baseline_input import (
    SmcContextBaselineInputPreparationResult,
)
from smc.domain.agents_md_baseline_input_preparation import (
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.contextual_baseline_run_specification import (
    CANONICAL_CONTEXTUAL_BASELINE_RUN_SPECIFICATION_V1,
    ContextualBaselineRunSpecificationFailure,
    ContextualBaselineRunSpecificationFailureReason,
    ContextualBaselineRunSpecificationOutcome,
    ContextualBaselineRunSpecificationSuccess,
    ContextualInvocationMessage,
    ContextualInvocationMessageRole,
)
from smc.domain.manual_file_selection import ManualFilesBaselineInputPreparationSuccess
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyExecutableRunnerConfiguration,
)

type ContextualBaselineInputPreparationResult = (
    AgentsMdBaselineInputPreparationResult
    | ManualFilesBaselineInputPreparationResult
    | SmcContextBaselineInputPreparationResult
)
type ContextualBaselineRunSpecificationResult = (
    ContextualBaselineRunSpecificationSuccess
    | ContextualBaselineRunSpecificationFailure
    | ContextualBaselineInputPreparationResult
)


class DeterministicContextualBaselineRunSpecificationPreparer:
    def prepare(
        self,
        preparation: ContextualBaselineInputPreparationResult,
        runner_configuration: UserPromptOnlyExecutableRunnerConfiguration,
    ) -> ContextualBaselineRunSpecificationResult:
        if not isinstance(
            preparation,
            AgentsMdBaselineInputPreparationSuccess
            | ManualFilesBaselineInputPreparationSuccess
            | SmcContextBaselineInputPreparationSuccess,
        ):
            return preparation
        if runner_configuration != QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION:
            return ContextualBaselineRunSpecificationFailure(
                format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUN_SPECIFICATION_V1,
                outcome=ContextualBaselineRunSpecificationOutcome.FAILED,
                reason=ContextualBaselineRunSpecificationFailureReason.UNSUPPORTED_CONFIGURATION,
                source_preparation=preparation,
                runner_configuration=runner_configuration,
            )
        return ContextualBaselineRunSpecificationSuccess(
            format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUN_SPECIFICATION_V1,
            outcome=ContextualBaselineRunSpecificationOutcome.SUCCEEDED,
            source_preparation=preparation,
            runner_configuration=runner_configuration,
            system_prompt=preparation.baseline_input,
            messages=(
                ContextualInvocationMessage(
                    role=ContextualInvocationMessageRole.SYSTEM,
                    content=preparation.baseline_input,
                ),
                ContextualInvocationMessage(
                    role=ContextualInvocationMessageRole.USER,
                    content=preparation.source_preparation.selected_task.prompt,
                ),
            ),
        )
