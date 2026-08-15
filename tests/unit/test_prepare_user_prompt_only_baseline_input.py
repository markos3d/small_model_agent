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
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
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

EXPECTED_DOCUMENT = (
    Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
)


def _successful_load() -> BenchmarkSuiteJsonLoadSuccess:
    result = ExplicitPathBenchmarkSuiteJsonLoader().load(EXPECTED_DOCUMENT)
    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    return result


def test_prepares_only_the_exact_task_prompt_and_preserves_the_source_chain() -> None:
    load_result = _successful_load()
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        "customer-filtering",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)

    result = DeterministicUserPromptOnlyBaselineInputPreparer().prepare(preparation)

    assert isinstance(result, UserPromptOnlyBaselineInputPreparationSuccess)
    assert result.format_identity is CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1
    assert result.outcome is UserPromptOnlyBaselineInputPreparationOutcome.SUCCEEDED
    assert result.source_preparation is preparation
    assert result.source_preparation.source_load_result is load_result
    assert result.source_preparation.source_load_result.document_bytes is load_result.document_bytes
    assert (
        result.source_preparation.source_load_result.decoding_result is load_result.decoding_result
    )
    assert result.source_preparation.selected_task is preparation.selected_task
    assert result.source_preparation.selected_task.repository_version == "abc123"
    assert (
        result.source_preparation.selected_task.expected_evidence
        is preparation.selected_task.expected_evidence
    )
    assert result.source_preparation.baseline_identity is BenchmarkBaselineIdentity.USER_PROMPT_ONLY
    assert result.baseline_input == preparation.selected_task.prompt
    assert result.model_dump().keys() == {
        "format_identity",
        "outcome",
        "source_preparation",
        "baseline_input",
    }


def test_non_user_prompt_only_success_returns_closed_failure() -> None:
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        _successful_load(),
        "customer-filtering",
        BenchmarkBaselineIdentity.AGENTS_MD,
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)

    result = DeterministicUserPromptOnlyBaselineInputPreparer().prepare(preparation)

    assert isinstance(result, UserPromptOnlyBaselineInputPreparationFailure)
    assert result.outcome is UserPromptOnlyBaselineInputPreparationOutcome.FAILED
    assert (
        result.reason
        is UserPromptOnlyBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY
    )
    assert result.source_preparation is preparation


def test_upstream_preparation_and_decoder_failures_pass_through_unchanged(
    tmp_path: Path,
) -> None:
    task_failure = DeterministicBenchmarkTaskPreparer().prepare(
        _successful_load(),
        "missing-task",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    assert isinstance(task_failure, BenchmarkTaskPreparationFailure)
    assert DeterministicUserPromptOnlyBaselineInputPreparer().prepare(task_failure) is task_failure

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
        DeterministicUserPromptOnlyBaselineInputPreparer().prepare(decoder_failure)
        is decoder_failure
    )


def test_contract_is_closed_immutable_and_continuous() -> None:
    preparation = DeterministicBenchmarkTaskPreparer().prepare(
        _successful_load(),
        "customer-filtering",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)
    success = DeterministicUserPromptOnlyBaselineInputPreparer().prepare(preparation)
    assert isinstance(success, UserPromptOnlyBaselineInputPreparationSuccess)

    with pytest.raises(ValidationError):
        success.baseline_input = "changed"
    with pytest.raises(ValidationError, match="must equal the exact task prompt"):
        UserPromptOnlyBaselineInputPreparationSuccess(
            format_identity=CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1,
            outcome=UserPromptOnlyBaselineInputPreparationOutcome.SUCCEEDED,
            source_preparation=preparation,
            baseline_input="changed",
        )
    with pytest.raises(ValidationError, match="requires a non-user_prompt_only baseline"):
        UserPromptOnlyBaselineInputPreparationFailure(
            format_identity=CANONICAL_USER_PROMPT_ONLY_BASELINE_INPUT_PREPARATION_V1,
            outcome=UserPromptOnlyBaselineInputPreparationOutcome.FAILED,
            reason=(
                UserPromptOnlyBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY
            ),
            source_preparation=preparation,
        )
    with pytest.raises(ValidationError):
        UserPromptOnlyBaselineInputPreparationSuccess.model_validate(
            {**success.model_dump(), "unknown": "rejected"}
        )
