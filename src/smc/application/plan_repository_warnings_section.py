"""Plan canonical repository warnings from preserved hard-filter exclusions."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.serialize_repository_evidence import (
    RepositoryEvidenceSerializationResult,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.repository_evidence import (
    HARD_FILTER_REPOSITORY_WARNINGS_PLANNER_V1,
    RepositoryWarningsSectionPlan,
    SerializedRepositoryEvidenceSection,
    planned_repository_warning,
    repository_evidence_hard_filter_exclusions,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryWarningsSectionPlanningResult = (
    RepositoryWarningsSectionPlan
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class PlanRepositoryWarningsSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    repository_evidence_result: RepositoryEvidenceSerializationResult


class DeterministicRepositoryWarningsSectionPlanner:
    """Project existing dangerous-example evidence without changing retrieval."""

    def plan(
        self,
        request: PlanRepositoryWarningsSectionRequest,
    ) -> RepositoryWarningsSectionPlanningResult:
        source = request.repository_evidence_result
        if not isinstance(source, SerializedRepositoryEvidenceSection):
            return source

        warnings = tuple(
            planned_repository_warning(exclusion, evidence_order)
            for evidence_order, exclusion in enumerate(
                repository_evidence_hard_filter_exclusions(source),
                start=1,
            )
        )
        return RepositoryWarningsSectionPlan(
            source_repository_evidence_section=source,
            planner_identity=HARD_FILTER_REPOSITORY_WARNINGS_PLANNER_V1,
            section=ContextSectionIdentity.WARNINGS,
            warnings=warnings,
        )
