from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError

from smc.application.compare_user_prompt_only_human_scores import (
    UserPromptOnlyHumanScoreComparisonResult,
)
from smc.application.produce_user_prompt_only_human_score_comparison_report import (
    UserPromptOnlyHumanScoreComparisonReportProducer,
)
from smc.domain.user_prompt_only_human_score_comparison import (
    UserPromptOnlyHumanScoreComparison,
)
from smc.domain.user_prompt_only_human_score_comparison_report import (
    CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_REPORT_V1,
    UserPromptOnlyHumanScoreComparisonReport,
)
from tests.unit.test_compare_user_prompt_only_human_scores import _comparison


@dataclass
class _ComparatorFake:
    result: UserPromptOnlyHumanScoreComparisonResult
    calls: list[tuple[str, str]] = field(default_factory=list)

    def compare(
        self,
        reference_run_id: str,
        candidate_run_id: str,
    ) -> UserPromptOnlyHumanScoreComparisonResult:
        self.calls.append((reference_run_id, candidate_run_id))
        return self.result


def test_report_retains_one_exact_comparison_without_parallel_evidence() -> None:
    comparison = _comparison()
    fake = _ComparatorFake(comparison)
    producer = UserPromptOnlyHumanScoreComparisonReportProducer(fake)  # type: ignore[arg-type]

    result = producer.produce("reference-run", "candidate-run")

    assert isinstance(result, UserPromptOnlyHumanScoreComparisonReport)
    assert fake.calls == [("reference-run", "candidate-run")]
    assert result.format_identity == CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_REPORT_V1
    assert result.comparison is comparison
    assert set(UserPromptOnlyHumanScoreComparisonReport.model_fields) == {
        "format_identity",
        "comparison",
    }
    assert not {
        "task_count",
        "rubric_comparisons",
        "threshold",
        "rank",
        "retrieval_comparison",
    }.intersection(UserPromptOnlyHumanScoreComparisonReport.model_fields)


def test_closed_comparison_failure_passes_through_unchanged() -> None:
    # Use the real comparator's closed failure type without granting the producer a lookup.
    from smc.application.compare_user_prompt_only_human_scores import (
        UserPromptOnlyHumanScoreComparator,
    )
    from tests.unit.test_compare_user_prompt_only_human_scores import _AggregatorFake

    closed = UserPromptOnlyHumanScoreComparator(_AggregatorFake({})).compare(  # type: ignore[arg-type]
        "same-run", "same-run"
    )
    assert not isinstance(closed, UserPromptOnlyHumanScoreComparison)
    fake = _ComparatorFake(closed)

    result = UserPromptOnlyHumanScoreComparisonReportProducer(fake).produce(  # type: ignore[arg-type]
        "same-run", "same-run"
    )

    assert result is closed
    assert fake.calls == [("same-run", "same-run")]


def test_report_rejects_an_unsupported_report_identity() -> None:
    comparison = _comparison()
    values = {
        "format_identity": {"name": "another_report", "version": 1},
        "comparison": comparison,
    }

    with pytest.raises(ValidationError):
        UserPromptOnlyHumanScoreComparisonReport.model_validate(values)


def test_report_revalidates_the_complete_retained_comparison() -> None:
    comparison = _comparison()
    invalid = comparison.model_copy(update={"task_count": 99})

    with pytest.raises(ValidationError):
        UserPromptOnlyHumanScoreComparisonReport(
            format_identity=CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_REPORT_V1,
            comparison=invalid,
        )
