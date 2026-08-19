from pathlib import Path

from smc.application.execute_contextual_baseline_suite import (
    ContextualBaselineSuiteExecutionCoordinator,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_runtime_observation_set import (
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from tests.unit.test_execute_contextual_baseline_suite import (
    _AgentsInputPreparer,
    _load,
    _runner,
)


def test_agents_md_suite_reaches_one_complete_contextual_observation_set(tmp_path: Path) -> None:
    result = ContextualBaselineSuiteExecutionCoordinator(_AgentsInputPreparer(), _runner()).execute(
        _load(tmp_path),
        BenchmarkBaselineIdentity.AGENTS_MD,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, ContextualBaselineRuntimeObservationSet)
    assert len(result.observations) == len(result.source_attempt_set.source_suite.tasks)
