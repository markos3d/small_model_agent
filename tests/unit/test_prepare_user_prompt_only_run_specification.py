from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_user_prompt_only_baseline_input import (
    DeterministicUserPromptOnlyBaselineInputPreparer,
)
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationFailure
from smc.domain.user_prompt_only_baseline_input_preparation import (
    UserPromptOnlyBaselineInputPreparationFailure,
    UserPromptOnlyBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1,
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    DeterministicGenerationConfiguration,
    DeterministicGenerationStrategy,
    InvocationMessage,
    InvocationMessageRole,
    ModelCheckpointIdentity,
    UserPromptOnlyExecutableRunnerConfiguration,
    UserPromptOnlyRunSpecificationFailure,
    UserPromptOnlyRunSpecificationFailureReason,
    UserPromptOnlyRunSpecificationOutcome,
    UserPromptOnlyRunSpecificationSuccess,
)

EXPECTED_DOCUMENT = (
    Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
)


def _load() -> BenchmarkSuiteJsonLoadSuccess:
    result = ExplicitPathBenchmarkSuiteJsonLoader().load(EXPECTED_DOCUMENT)
    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    return result


def _baseline_input(
    baseline: BenchmarkBaselineIdentity = BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
) -> UserPromptOnlyBaselineInputPreparationSuccess | UserPromptOnlyBaselineInputPreparationFailure:
    task_preparation = DeterministicBenchmarkTaskPreparer().prepare(
        _load(),
        "customer-filtering",
        baseline,
    )
    return DeterministicUserPromptOnlyBaselineInputPreparer().prepare(task_preparation)


def test_prepares_exact_user_message_and_preserves_complete_source_chain() -> None:
    baseline_input = _baseline_input()
    assert isinstance(baseline_input, UserPromptOnlyBaselineInputPreparationSuccess)

    result = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
        baseline_input,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )

    assert isinstance(result, UserPromptOnlyRunSpecificationSuccess)
    assert result.format_identity is CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1
    assert result.outcome is UserPromptOnlyRunSpecificationOutcome.SUCCEEDED
    assert result.source_preparation is baseline_input
    assert result.source_preparation.source_preparation.selected_task.prompt == (
        result.messages[0].content
    )
    assert result.runner_configuration is QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION
    assert result.system_prompt is None
    assert result.messages == (
        InvocationMessage(
            role=InvocationMessageRole.USER,
            content=baseline_input.baseline_input,
        ),
    )
    assert result.model_dump().keys() == {
        "format_identity",
        "outcome",
        "source_preparation",
        "runner_configuration",
        "system_prompt",
        "messages",
    }


def test_noncanonical_configuration_returns_closed_failure() -> None:
    baseline_input = _baseline_input()
    assert isinstance(baseline_input, UserPromptOnlyBaselineInputPreparationSuccess)
    unsupported = UserPromptOnlyExecutableRunnerConfiguration(
        model_checkpoint=ModelCheckpointIdentity(
            repository_id="unsloth/Qwen3.8-27B-NVFP4",
            revision="0" * 40,
        ),
        generation=DeterministicGenerationConfiguration(
            strategy=DeterministicGenerationStrategy.GREEDY,
            max_new_tokens=32_768,
            enable_thinking=True,
        ),
    )

    result = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
        baseline_input,
        unsupported,
    )

    assert isinstance(result, UserPromptOnlyRunSpecificationFailure)
    assert result.outcome is UserPromptOnlyRunSpecificationOutcome.FAILED
    assert result.reason is UserPromptOnlyRunSpecificationFailureReason.UNSUPPORTED_CONFIGURATION
    assert result.source_preparation is baseline_input
    assert result.runner_configuration is unsupported


def test_all_upstream_failures_pass_through_unchanged(tmp_path: Path) -> None:
    unsupported_baseline = _baseline_input(BenchmarkBaselineIdentity.AGENTS_MD)
    assert isinstance(unsupported_baseline, UserPromptOnlyBaselineInputPreparationFailure)
    preparer = DeterministicUserPromptOnlyRunSpecificationPreparer()
    assert (
        preparer.prepare(
            unsupported_baseline,
            QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
        )
        is unsupported_baseline
    )

    task_failure = DeterministicBenchmarkTaskPreparer().prepare(
        _load(),
        "missing-task",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    assert isinstance(task_failure, BenchmarkTaskPreparationFailure)
    assert (
        preparer.prepare(task_failure, QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION)
        is task_failure
    )

    noncanonical_path = tmp_path / "suite.json"
    noncanonical_path.write_bytes(EXPECTED_DOCUMENT.read_bytes().removesuffix(b"\n"))
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(noncanonical_path)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)
    decoder_failure = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        "customer-filtering",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    assert isinstance(decoder_failure, BenchmarkSuiteJsonDecodingFailure)
    assert (
        preparer.prepare(decoder_failure, QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION)
        is decoder_failure
    )


def test_contract_is_closed_immutable_and_rejects_discontinuity() -> None:
    baseline_input = _baseline_input()
    assert isinstance(baseline_input, UserPromptOnlyBaselineInputPreparationSuccess)
    result = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
        baseline_input,
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(result, UserPromptOnlyRunSpecificationSuccess)

    with pytest.raises(ValidationError):
        result.system_prompt = "system"
    with pytest.raises(ValidationError, match="only the exact baseline input"):
        UserPromptOnlyRunSpecificationSuccess(
            format_identity=CANONICAL_USER_PROMPT_ONLY_RUN_SPECIFICATION_V1,
            outcome=UserPromptOnlyRunSpecificationOutcome.SUCCEEDED,
            source_preparation=baseline_input,
            runner_configuration=QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
            system_prompt=None,
            messages=(InvocationMessage(role=InvocationMessageRole.USER, content="changed"),),
        )
