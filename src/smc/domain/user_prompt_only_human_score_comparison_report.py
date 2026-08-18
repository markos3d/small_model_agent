"""Versioned report contract for one exact human-score comparison."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.user_prompt_only_human_score_comparison import (
    UserPromptOnlyHumanScoreComparison,
)


class UserPromptOnlyHumanScoreComparisonReportIdentity(BaseModel):
    """Stable name and version of the human-score comparison report."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_REPORT_V1 = (
    UserPromptOnlyHumanScoreComparisonReportIdentity(
        name="canonical_user_prompt_only_human_score_comparison_report",
        version=1,
    )
)


class UserPromptOnlyHumanScoreComparisonReport(BaseModel):
    """One deterministic presentation retaining its exact source comparison."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyHumanScoreComparisonReportIdentity
    comparison: InstanceOf[UserPromptOnlyHumanScoreComparison]

    @model_validator(mode="after")
    def validate_report(self) -> UserPromptOnlyHumanScoreComparisonReport:
        if self.format_identity != CANONICAL_USER_PROMPT_ONLY_HUMAN_SCORE_COMPARISON_REPORT_V1:
            raise ValueError("human-score comparison report requires the supported identity")
        source = self.comparison
        UserPromptOnlyHumanScoreComparison(
            format_identity=source.format_identity,
            reference_run_id=source.reference_run_id,
            candidate_run_id=source.candidate_run_id,
            suite_id=source.suite_id,
            baseline_identity=source.baseline_identity,
            model_checkpoint=source.model_checkpoint,
            task_count=source.task_count,
            rubric_comparisons=source.rubric_comparisons,
            cross_rubric_comparison=source.cross_rubric_comparison,
            reference_aggregation=source.reference_aggregation,
            candidate_aggregation=source.candidate_aggregation,
        )
        return self
