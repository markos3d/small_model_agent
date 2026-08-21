"""Deterministic report retaining one exact cross-baseline comparison."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.cross_baseline_human_score_comparison import (
    CrossBaselineHumanScoreComparison,
)


class CrossBaselineHumanScoreComparisonReportIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_REPORT_V1 = (
    CrossBaselineHumanScoreComparisonReportIdentity(
        name="canonical_cross_baseline_human_score_comparison_report", version=1
    )
)


class CrossBaselineHumanScoreComparisonReport(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: CrossBaselineHumanScoreComparisonReportIdentity
    comparison: InstanceOf[CrossBaselineHumanScoreComparison]

    @model_validator(mode="after")
    def validate_report(self) -> CrossBaselineHumanScoreComparisonReport:
        if self.format_identity != CANONICAL_CROSS_BASELINE_HUMAN_SCORE_COMPARISON_REPORT_V1:
            raise ValueError("cross-baseline comparison report requires its identity")
        source = self.comparison
        CrossBaselineHumanScoreComparison(
            format_identity=source.format_identity,
            reference_source=source.reference_source,
            candidate_source=source.candidate_source,
            suite_id=source.suite_id,
            model_checkpoint=source.model_checkpoint,
            task_count=source.task_count,
            rubric_comparisons=source.rubric_comparisons,
            cross_rubric_comparison=source.cross_rubric_comparison,
            reference_aggregation=source.reference_aggregation,
            candidate_aggregation=source.candidate_aggregation,
        )
        return self
