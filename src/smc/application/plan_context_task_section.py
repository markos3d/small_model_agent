"""Plan the canonical structured task section from an existing context."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smc.application.serialize_context import ContextSerializationResult
from smc.domain.context import SerializedContext
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_task import (
    CONTEXT_TASK_SECTION_PLANNER_V1,
    ContextTaskSectionPlan,
    serialized_context_task_classification,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextTaskSectionPlanningResult = (
    ContextTaskSectionPlan
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class PlanContextTaskSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    context_result: ContextSerializationResult
    task_text: str = Field(strict=True)


class DeterministicContextTaskSectionPlanner:
    """Attach explicit task text and the exact retained classification."""

    def plan(self, request: PlanContextTaskSectionRequest) -> ContextTaskSectionPlanningResult:
        source = request.context_result
        if not isinstance(source, SerializedContext):
            return source

        return ContextTaskSectionPlan(
            source_context=source,
            planner_identity=CONTEXT_TASK_SECTION_PLANNER_V1,
            section=ContextSectionIdentity.TASK,
            task_text=request.task_text,
            classification=serialized_context_task_classification(source),
        )
