from __future__ import annotations

from pathlib import Path

import pytest

from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_contextual_baseline_run_specification import (
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.application.prepare_manual_files_baseline_input import (
    DeterministicManualFilesBaselineInputPreparer,
)
from smc.application.prepare_smc_context_baseline_input import (
    DeterministicSmcContextBaselineInputPreparer,
)
from smc.domain.agents_md_baseline_input_preparation import (
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.context_json_accounting import ContextJsonTokenAccounting
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationFailure,
    ContextualBaselineRunSpecificationFailureReason,
    ContextualBaselineRunSpecificationSuccess,
    ContextualInvocationMessageRole,
)
from smc.domain.manual_file_selection import ManualFilesBaselineInputPreparationSuccess
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_CHECKPOINT,
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.unit.test_manual_file_selection import (
    REVISION as MANUAL_REVISION,
)
from tests.unit.test_manual_file_selection import (
    _manifest_load,
    _suite_and_preparation,
)
from tests.unit.test_manual_file_selection import (
    _Source as ManualSource,
)
from tests.unit.test_prepare_agents_md_baseline_input import (
    REVISION as AGENTS_REVISION,
)
from tests.unit.test_prepare_agents_md_baseline_input import (
    _content,
)
from tests.unit.test_prepare_agents_md_baseline_input import (
    _preparation as agents_task_preparation,
)
from tests.unit.test_prepare_agents_md_baseline_input import (
    _Source as AgentsSource,
)
from tests.unit.test_prepare_smc_context_baseline_input import (
    REVISION as SMC_REVISION,
)
from tests.unit.test_prepare_smc_context_baseline_input import (
    _context,
)
from tests.unit.test_prepare_smc_context_baseline_input import (
    _preparation as smc_task_preparation,
)


def _agents(tmp_path: Path) -> AgentsMdBaselineInputPreparationSuccess:
    result = DeterministicAgentsMdBaselineInputPreparer(AgentsSource(_content())).prepare(
        agents_task_preparation(tmp_path, BenchmarkBaselineIdentity.AGENTS_MD),
        AGENTS_REVISION,
    )
    assert isinstance(result, AgentsMdBaselineInputPreparationSuccess)
    return result


def _manual(tmp_path: Path) -> ManualFilesBaselineInputPreparationSuccess:
    _, task = _suite_and_preparation(tmp_path)
    result = DeterministicManualFilesBaselineInputPreparer(ManualSource()).prepare(
        task, _manifest_load(tmp_path), MANUAL_REVISION
    )
    assert isinstance(result, ManualFilesBaselineInputPreparationSuccess)
    return result


def _smc(tmp_path: Path) -> SmcContextBaselineInputPreparationSuccess:
    context = _context()
    assert isinstance(context, ContextJsonTokenAccounting)
    result = DeterministicSmcContextBaselineInputPreparer().prepare(
        smc_task_preparation(tmp_path), context, SMC_REVISION
    )
    assert isinstance(result, SmcContextBaselineInputPreparationSuccess)
    return result


@pytest.mark.parametrize("factory", (_agents, _manual, _smc))
def test_contextual_baselines_use_exact_system_then_user_messages(
    tmp_path: Path,
    factory: object,
) -> None:
    preparation = factory(tmp_path)  # type: ignore[operator]

    result = DeterministicContextualBaselineRunSpecificationPreparer().prepare(
        preparation,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, ContextualBaselineRunSpecificationSuccess)
    assert result.source_preparation is preparation
    assert result.runner_configuration.model_checkpoint is QWEN38_27B_NVFP4_CHECKPOINT
    assert [message.role for message in result.messages] == [
        ContextualInvocationMessageRole.SYSTEM,
        ContextualInvocationMessageRole.USER,
    ]
    assert result.system_prompt == preparation.baseline_input
    assert result.messages[0].content == preparation.baseline_input
    assert result.messages[1].content == preparation.source_preparation.selected_task.prompt


def test_noncanonical_configuration_fails_and_upstream_failure_passes_through(
    tmp_path: Path,
) -> None:
    preparation = _agents(tmp_path)
    unsupported = QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION.model_copy(
        update={
            "generation": (
                QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION.generation.model_copy(
                    update={"max_new_tokens": 1}
                )
            )
        }
    )
    preparer = DeterministicContextualBaselineRunSpecificationPreparer()

    result = preparer.prepare(preparation, unsupported)

    assert isinstance(result, ContextualBaselineRunSpecificationFailure)
    assert result.reason is (
        ContextualBaselineRunSpecificationFailureReason.UNSUPPORTED_CONFIGURATION
    )

    upstream = DeterministicAgentsMdBaselineInputPreparer(AgentsSource(_content())).prepare(
        agents_task_preparation(tmp_path, BenchmarkBaselineIdentity.USER_PROMPT_ONLY),
        AGENTS_REVISION,
    )
    assert (
        preparer.prepare(
            upstream,
            QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
        )
        is upstream
    )
