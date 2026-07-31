"""Plan canonical structured directives for context-only output."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.serialize_repository_warnings import RepositoryWarningsSerializationResult
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.output_contract import (
    CONTEXT_ONLY_OUTPUT_CONTRACT_PLANNER_V1,
    OutputContractSectionPlan,
    canonical_output_prohibition_directives,
    canonical_required_response_element_directives,
)
from smc.domain.repository_evidence import SerializedRepositoryWarningsSection
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type OutputContractSectionPlanningResult = (
    OutputContractSectionPlan
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class PlanOutputContractSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    repository_warnings_result: RepositoryWarningsSerializationResult


class DeterministicOutputContractSectionPlanner:
    """Attach the closed context-only directives to a complete warnings section."""

    def plan(
        self,
        request: PlanOutputContractSectionRequest,
    ) -> OutputContractSectionPlanningResult:
        source = request.repository_warnings_result
        if not isinstance(source, SerializedRepositoryWarningsSection):
            return source

        return OutputContractSectionPlan(
            source_repository_warnings_section=source,
            planner_identity=CONTEXT_ONLY_OUTPUT_CONTRACT_PLANNER_V1,
            section=ContextSectionIdentity.OUTPUT_CONTRACT,
            required_response_elements=canonical_required_response_element_directives(),
            prohibitions=canonical_output_prohibition_directives(),
        )
