"""Excerpt planned repository evidence as exact unchanged full-file line ranges."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.plan_repository_evidence_representations import (
    RepositoryEvidenceRepresentationPlanningResult,
)
from smc.domain.context_input import (
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.repository_evidence import (
    ADMITTED_FULL_FILE_LINE_EXCERPTER_V1,
    RepositoryEvidenceExcerptPlan,
    RepositoryEvidenceRepresentationPlan,
    repository_evidence_full_file_excerpt,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryEvidenceExcerptingResult = (
    RepositoryEvidenceExcerptPlan
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class ExcerptRepositoryEvidenceFilesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    representation_result: RepositoryEvidenceRepresentationPlanningResult


class DeterministicRepositoryEvidenceFileExcerpter:
    """Map every planned full file to one exact, ordered line-range excerpt."""

    def excerpt(
        self,
        request: ExcerptRepositoryEvidenceFilesRequest,
    ) -> RepositoryEvidenceExcerptingResult:
        source = request.representation_result
        if not isinstance(source, RepositoryEvidenceRepresentationPlan):
            return source

        selection = source.source_handoff.repository_context_input_result
        if not isinstance(selection, RepositoryContextInputBudgetSelection):
            raise ValueError("successful representation plan requires a successful selection")
        estimator_identity = selection.estimator_identity
        excerpts = tuple(
            repository_evidence_full_file_excerpt(
                representation,
                estimator_identity,
                excerpt_order,
            )
            for excerpt_order, representation in enumerate(
                source.planned_representations,
                start=1,
            )
        )
        excerpt_tokens = sum(item.estimated_tokens for item in excerpts)
        return RepositoryEvidenceExcerptPlan(
            source_representation_plan=source,
            excerpting_identity=ADMITTED_FULL_FILE_LINE_EXCERPTER_V1,
            estimator_identity=estimator_identity,
            maximum_tokens=source.maximum_tokens,
            maximum_context_tokens=source.maximum_context_tokens,
            repository_evidence_capacity_tokens=source.repository_evidence_capacity_tokens,
            planned_representation_tokens=source.planned_representation_tokens,
            excerpts=excerpts,
            excerpt_tokens=excerpt_tokens,
            remaining_repository_evidence_tokens=(
                source.repository_evidence_capacity_tokens - excerpt_tokens
            ),
        )
