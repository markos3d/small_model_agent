"""Serialize one planned context task section without changing its evidence."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.plan_context_task_section import ContextTaskSectionPlanningResult
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_task import (
    ContextTaskSectionPlan,
    SerializedContextTaskSection,
    serialized_context_task_section,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextTaskSectionSerializationResult = (
    SerializedContextTaskSection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SerializeContextTaskSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    task_section_result: ContextTaskSectionPlanningResult


class DeterministicContextTaskSectionSerializer:
    """Project a complete task-section plan into canonical structured form."""

    def serialize(
        self,
        request: SerializeContextTaskSectionRequest,
    ) -> ContextTaskSectionSerializationResult:
        source = request.task_section_result
        if not isinstance(source, ContextTaskSectionPlan):
            return source
        return serialized_context_task_section(source)
