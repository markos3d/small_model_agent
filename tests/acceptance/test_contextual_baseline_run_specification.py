from __future__ import annotations

from pathlib import Path

from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_contextual_baseline_run_specification import (
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.domain.agents_md_baseline_input_preparation import (
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.unit.test_prepare_agents_md_baseline_input import (
    REVISION,
    _content,
    _preparation,
    _Source,
)


def test_contextual_run_spec_keeps_agents_input_and_task_separate(tmp_path: Path) -> None:
    baseline = DeterministicAgentsMdBaselineInputPreparer(_Source(_content())).prepare(
        _preparation(tmp_path, BenchmarkBaselineIdentity.AGENTS_MD), REVISION
    )
    assert isinstance(baseline, AgentsMdBaselineInputPreparationSuccess)

    result = DeterministicContextualBaselineRunSpecificationPreparer().prepare(
        baseline, QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION
    )

    assert isinstance(result, ContextualBaselineRunSpecificationSuccess)
    assert [message.role.value for message in result.messages] == ["system", "user"]
    assert result.messages[0].content == baseline.baseline_input
    assert result.messages[1].content == baseline.source_preparation.selected_task.prompt
