from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.benchmark_task_preparation import (
    CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
    BenchmarkTaskPreparationFailure,
    BenchmarkTaskPreparationFailureReason,
    BenchmarkTaskPreparationFormatIdentity,
    BenchmarkTaskPreparationOutcome,
    BenchmarkTaskPreparationSuccess,
)

EXPECTED_DOCUMENT = (
    Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
)


def _successful_load() -> BenchmarkSuiteJsonLoadSuccess:
    result = ExplicitPathBenchmarkSuiteJsonLoader().load(EXPECTED_DOCUMENT)
    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    return result


def test_prepares_exactly_one_task_and_preserves_the_complete_source_chain() -> None:
    load_result = _successful_load()
    decoding_result = load_result.decoding_result
    assert hasattr(decoding_result, "suite")
    selected_task = decoding_result.suite.tasks[1]

    result = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        "invoice-query",
        BenchmarkBaselineIdentity.AGENTS_MD,
    )

    assert isinstance(result, BenchmarkTaskPreparationSuccess)
    assert result.format_identity is CANONICAL_BENCHMARK_TASK_PREPARATION_V1
    assert result.outcome is BenchmarkTaskPreparationOutcome.SUCCEEDED
    assert result.source_load_result is load_result
    assert result.source_load_result.document_bytes is load_result.document_bytes
    assert result.source_load_result.decoding_result is decoding_result
    assert result.selected_task is selected_task
    assert result.selected_task.repository_version == "def456"
    assert result.selected_task.expected_evidence is selected_task.expected_evidence
    assert result.baseline_identity is BenchmarkBaselineIdentity.AGENTS_MD


def test_unknown_explicit_task_id_returns_closed_canonical_suite_evidence() -> None:
    load_result = _successful_load()

    first = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        "missing-task",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )
    second = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        "missing-task",
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
    )

    assert first == second
    assert isinstance(first, BenchmarkTaskPreparationFailure)
    assert first.outcome is BenchmarkTaskPreparationOutcome.FAILED
    assert first.reason is BenchmarkTaskPreparationFailureReason.UNKNOWN_TASK_ID
    assert first.source_load_result is load_result
    assert first.baseline_identity is BenchmarkBaselineIdentity.USER_PROMPT_ONLY
    assert first.requested_task_id == "missing-task"
    assert first.available_task_ids == ("customer-filtering", "invoice-query")


def test_decoder_failure_passes_through_unchanged(tmp_path: Path) -> None:
    source_path = tmp_path / "suite.json"
    source_path.write_bytes(EXPECTED_DOCUMENT.read_bytes().removesuffix(b"\n"))
    load_result = ExplicitPathBenchmarkSuiteJsonLoader().load(source_path)
    assert isinstance(load_result, BenchmarkSuiteJsonLoadSuccess)
    decoder_failure = load_result.decoding_result
    assert isinstance(decoder_failure, BenchmarkSuiteJsonDecodingFailure)

    result = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        "customer-filtering",
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
    )

    assert result is decoder_failure


def test_preparation_contract_is_closed_immutable_and_continuous() -> None:
    load_result = _successful_load()
    decoding_result = load_result.decoding_result
    assert hasattr(decoding_result, "suite")
    selected_task = decoding_result.suite.tasks[0]
    success = DeterministicBenchmarkTaskPreparer().prepare(
        load_result,
        selected_task.task_id,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
    )
    assert isinstance(success, BenchmarkTaskPreparationSuccess)

    with pytest.raises(ValidationError):
        success.selected_task = decoding_result.suite.tasks[1]
    with pytest.raises(ValidationError, match="supported format identity"):
        BenchmarkTaskPreparationSuccess(
            format_identity=BenchmarkTaskPreparationFormatIdentity(
                name="canonical_benchmark_task_preparation",
                version=2,
            ),
            outcome=BenchmarkTaskPreparationOutcome.SUCCEEDED,
            source_load_result=load_result,
            baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
            selected_task=selected_task,
        )
    with pytest.raises(ValidationError, match="unchanged selected suite task"):
        BenchmarkTaskPreparationSuccess(
            format_identity=CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
            outcome=BenchmarkTaskPreparationOutcome.SUCCEEDED,
            source_load_result=load_result,
            baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
            selected_task=selected_task.model_copy(),
        )
    with pytest.raises(ValidationError, match="every canonical suite task ID"):
        BenchmarkTaskPreparationFailure(
            format_identity=CANONICAL_BENCHMARK_TASK_PREPARATION_V1,
            outcome=BenchmarkTaskPreparationOutcome.FAILED,
            reason=BenchmarkTaskPreparationFailureReason.UNKNOWN_TASK_ID,
            source_load_result=load_result,
            baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
            requested_task_id="missing-task",
            available_task_ids=("invoice-query",),
        )
    with pytest.raises(ValidationError):
        BenchmarkTaskPreparationSuccess.model_validate(
            {**success.model_dump(), "unknown": "rejected"}
        )
