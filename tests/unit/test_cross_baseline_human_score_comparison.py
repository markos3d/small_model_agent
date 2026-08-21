from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from smc.application.aggregate_contextual_human_scores import ContextualHumanScoreAggregator
from smc.application.aggregate_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreAggregator,
)
from smc.application.compare_cross_baseline_human_scores import (
    CrossBaselineHumanScoreComparator,
)
from smc.application.produce_cross_baseline_human_score_comparison_report import (
    CrossBaselineHumanScoreComparisonReportProducer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_score_aggregation import ContextualHumanScoreAggregation
from smc.domain.cross_baseline_human_score_comparison import (
    CrossBaselineHumanScoreComparison,
    CrossBaselineHumanScoreComparisonFailure,
    CrossBaselineHumanScoreComparisonFailureReason,
)
from smc.domain.cross_baseline_human_score_comparison_report import (
    CrossBaselineHumanScoreComparisonReport,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageOutcome,
)
from smc.domain.user_prompt_only_human_score_aggregation import (
    UserPromptOnlyHumanScoreAggregation,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    ModelCheckpointIdentity,
)
from smc.domain.user_prompt_only_trace_storage import UserPromptOnlyTraceSetStored
from tests.unit.test_aggregate_user_prompt_only_human_scores import (
    _CompletedSheetLookupFake,
)
from tests.unit.test_build_and_store_user_prompt_only_trace_set import (
    _RecordingTraceSetStorageFake,
)
from tests.unit.test_contextual_human_score_reporting import _stored_coordinator
from tests.unit.test_execute_contextual_baseline_suite import _load as _contextual_load
from tests.unit.test_execute_user_prompt_only_suite import (
    _coordinator as _user_suite_coordinator,
)
from tests.unit.test_execute_user_prompt_only_suite import (
    _ScriptedEvidenceTakingRunner,
)
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)


def _user_aggregation(tmp_path: Path, run_id: str) -> UserPromptOnlyHumanScoreAggregation:
    executed = _user_suite_coordinator(
        _ScriptedEvidenceTakingRunner(("First answer.\n", "Second answer.\n")),
        _RecordingTraceSetStorageFake(),
    ).execute(
        run_id,
        _contextual_load(tmp_path),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(executed, UserPromptOnlyTraceSetStored)
    completed = _completed_sheet(executed.source_trace_set)
    found = UserPromptOnlyCompletedHumanScoringSheetFound(
        format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FOUND,
        completed_sheet=completed,
    )
    result = UserPromptOnlyHumanScoreAggregator(  # type: ignore[arg-type]
        _CompletedSheetLookupFake(found)
    ).aggregate(run_id)
    assert isinstance(result, UserPromptOnlyHumanScoreAggregation)
    return result


@dataclass
class _AggregatorFake:
    result: object
    calls: list[tuple[object, ...]] = field(default_factory=list)

    def aggregate(self, *arguments: object) -> object:
        self.calls.append(arguments)
        return self.result


def _comparator(
    tmp_path: Path,
) -> tuple[CrossBaselineHumanScoreComparator, _AggregatorFake, _AggregatorFake, str]:
    storage, run_id = _stored_coordinator(tmp_path)
    contextual = ContextualHumanScoreAggregator(storage).aggregate(
        BenchmarkBaselineIdentity.AGENTS_MD, run_id
    )
    user = _user_aggregation(tmp_path, run_id)
    user_fake = _AggregatorFake(user)
    contextual_fake = _AggregatorFake(contextual)
    comparator = CrossBaselineHumanScoreComparator(
        user_fake,  # type: ignore[arg-type]
        contextual_fake,  # type: ignore[arg-type]
    )
    return comparator, user_fake, contextual_fake, run_id


def test_same_run_id_is_valid_across_distinct_baseline_namespaces(tmp_path: Path) -> None:
    comparator, user, contextual, run_id = _comparator(tmp_path)

    result = comparator.compare(
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        run_id,
        BenchmarkBaselineIdentity.AGENTS_MD,
        run_id,
    )

    assert isinstance(result, CrossBaselineHumanScoreComparison)
    assert result.reference_source.run_id == result.candidate_source.run_id == run_id
    assert result.reference_aggregation is user.result
    assert result.candidate_aggregation is contextual.result
    assert user.calls == [(run_id,)]
    assert contextual.calls == [(BenchmarkBaselineIdentity.AGENTS_MD, run_id)]
    assert result.task_count == 2
    assert result.rubric_comparisons[0].difference.denominator == 8
    assert result.cross_rubric_comparison.difference.denominator == 48


def test_identical_baselines_fail_before_any_lookup(tmp_path: Path) -> None:
    comparator, user, contextual, run_id = _comparator(tmp_path)

    result = comparator.compare(
        BenchmarkBaselineIdentity.AGENTS_MD,
        run_id,
        BenchmarkBaselineIdentity.AGENTS_MD,
        run_id,
    )

    assert isinstance(result, CrossBaselineHumanScoreComparisonFailure)
    assert result.reason is (
        CrossBaselineHumanScoreComparisonFailureReason.IDENTICAL_BASELINE_IDENTITIES
    )
    assert user.calls == []
    assert contextual.calls == []
    assert "run_id" not in result.model_dump()


def test_invalid_reference_run_id_fails_without_disclosing_it_or_loading(tmp_path: Path) -> None:
    comparator, user, contextual, _ = _comparator(tmp_path)

    result = comparator.compare(
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        " rejected id",
        BenchmarkBaselineIdentity.AGENTS_MD,
        "valid-run",
    )

    assert isinstance(result, CrossBaselineHumanScoreComparisonFailure)
    assert result.reason is (
        CrossBaselineHumanScoreComparisonFailureReason.INVALID_REFERENCE_RUN_ID
    )
    assert user.calls == []
    assert contextual.calls == []
    assert "rejected" not in result.model_dump_json()


def test_task_count_or_denominator_mismatch_fails_without_partial_scores(
    tmp_path: Path,
) -> None:
    comparator, _, contextual, run_id = _comparator(tmp_path)
    assert isinstance(contextual.result, ContextualHumanScoreAggregation)
    contextual.result = contextual.result.model_copy(update={"task_count": 1})

    result = comparator.compare(
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        run_id,
        BenchmarkBaselineIdentity.AGENTS_MD,
        run_id,
    )

    assert isinstance(result, CrossBaselineHumanScoreComparisonFailure)
    assert result.reason is (
        CrossBaselineHumanScoreComparisonFailureReason.INCOMPARABLE_SOURCE_EVIDENCE
    )
    assert set(result.model_dump()) == {
        "format_identity",
        "outcome",
        "reason",
        "reference_baseline_identity",
        "candidate_baseline_identity",
    }


def test_unpinned_source_checkpoint_is_incomparable(tmp_path: Path) -> None:
    comparator, _, contextual, run_id = _comparator(tmp_path)
    assert isinstance(contextual.result, ContextualHumanScoreAggregation)
    contextual.result = contextual.result.model_copy(
        update={
            "model_checkpoint": ModelCheckpointIdentity(
                repository_id="unsloth/Qwen3.8-27B-NVFP4",
                revision="0" * 40,
            )
        }
    )

    result = comparator.compare(
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        run_id,
        BenchmarkBaselineIdentity.AGENTS_MD,
        run_id,
    )

    assert isinstance(result, CrossBaselineHumanScoreComparisonFailure)
    assert result.reason is (
        CrossBaselineHumanScoreComparisonFailureReason.INCOMPARABLE_SOURCE_EVIDENCE
    )


def test_noncanonical_rubric_denominator_is_incomparable(tmp_path: Path) -> None:
    comparator, _, contextual, run_id = _comparator(tmp_path)
    assert isinstance(contextual.result, ContextualHumanScoreAggregation)
    rubrics = list(contextual.result.rubric_aggregations)
    rubrics[0] = rubrics[0].model_copy(update={"possible_score": 7})
    contextual.result = contextual.result.model_copy(update={"rubric_aggregations": tuple(rubrics)})

    result = comparator.compare(
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        run_id,
        BenchmarkBaselineIdentity.AGENTS_MD,
        run_id,
    )

    assert isinstance(result, CrossBaselineHumanScoreComparisonFailure)
    assert result.reason is (
        CrossBaselineHumanScoreComparisonFailureReason.INCOMPARABLE_SOURCE_EVIDENCE
    )


def test_comparison_report_retains_one_exact_comparison(tmp_path: Path) -> None:
    comparator, _, _, run_id = _comparator(tmp_path)

    result = CrossBaselineHumanScoreComparisonReportProducer(comparator).produce(
        BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
        run_id,
        BenchmarkBaselineIdentity.AGENTS_MD,
        run_id,
    )

    assert isinstance(result, CrossBaselineHumanScoreComparisonReport)
    assert result.comparison.reference_source.run_id == run_id
    assert "scorer" not in str(result.model_dump())
