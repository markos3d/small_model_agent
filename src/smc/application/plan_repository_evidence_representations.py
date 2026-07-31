"""Plan unchanged full-file representations for admitted repository evidence."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.domain.context_input import (
    RepositoryContextInputBudgetSelection,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.repository_evidence import (
    ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1,
    RepositoryEvidenceRepresentationPlan,
    RepositoryEvidenceSectionBudgetHandoff,
    planned_full_file_repository_evidence_representation,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryEvidenceRepresentationPlanningResult = (
    RepositoryEvidenceRepresentationPlan
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class PlanRepositoryEvidenceRepresentationsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    handoff: RepositoryEvidenceSectionBudgetHandoff


class DeterministicRepositoryEvidenceRepresentationPlanner:
    """Map only the admitted prefix to exact full-file representation metadata."""

    def plan(
        self,
        request: PlanRepositoryEvidenceRepresentationsRequest,
    ) -> RepositoryEvidenceRepresentationPlanningResult:
        handoff = request.handoff
        selection = handoff.repository_context_input_result
        if not isinstance(selection, RepositoryContextInputBudgetSelection):
            return selection

        representations = tuple(
            planned_full_file_repository_evidence_representation(item, order)
            for order, item in enumerate(selection.admitted_inputs, start=1)
        )
        planned_tokens = sum(item.estimated_tokens for item in representations)
        return RepositoryEvidenceRepresentationPlan(
            source_handoff=handoff,
            planner_identity=ADMITTED_FULL_FILE_REPRESENTATION_PLANNER_V1,
            maximum_tokens=handoff.maximum_tokens,
            maximum_context_tokens=handoff.maximum_context_tokens,
            repository_evidence_capacity_tokens=handoff.repository_evidence_capacity_tokens,
            planned_representations=representations,
            planned_representation_tokens=planned_tokens,
            remaining_repository_evidence_tokens=(
                handoff.repository_evidence_capacity_tokens - planned_tokens
            ),
        )
