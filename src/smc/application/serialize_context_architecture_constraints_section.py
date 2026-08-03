"""Serialize planned architecture constraints into one canonical structured section."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.plan_context_architecture_constraints_section import (
    ContextArchitectureConstraintsSectionPlanningResult,
)
from smc.domain.context_architecture import (
    CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1,
    ArchitectureConstraintsSectionPlan,
    SerializedArchitectureConstraintsSection,
    serialized_architecture_constraint_item,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextArchitectureConstraintsSectionSerializationResult = (
    SerializedArchitectureConstraintsSection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SerializeContextArchitectureConstraintsSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    architecture_constraints_result: ContextArchitectureConstraintsSectionPlanningResult


class DeterministicContextArchitectureConstraintsSectionSerializer:
    """Project every selected decision one-to-one into a canonical section."""

    def serialize(
        self,
        request: SerializeContextArchitectureConstraintsSectionRequest,
    ) -> ContextArchitectureConstraintsSectionSerializationResult:
        source = request.architecture_constraints_result
        if not isinstance(source, ArchitectureConstraintsSectionPlan):
            return source

        items = tuple(
            serialized_architecture_constraint_item(constraint, section_order)
            for section_order, constraint in enumerate(
                source.architecture_constraints,
                start=1,
            )
        )
        return SerializedArchitectureConstraintsSection(
            source_architecture_constraints_plan=source,
            serializer_identity=CANONICAL_ARCHITECTURE_CONSTRAINTS_SECTION_SERIALIZER_V1,
            section=ContextSectionIdentity.ARCHITECTURE,
            items=items,
            excluded_as_mandatory_rule_ids=source.excluded_as_mandatory_rule_ids,
        )
