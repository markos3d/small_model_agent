"""Serialize planned approved patterns into one canonical structured section."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.plan_context_approved_patterns_section import (
    ContextApprovedPatternsSectionPlanningResult,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_patterns import (
    CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1,
    ApprovedPatternsSectionPlan,
    SerializedApprovedPatternsSection,
    selected_pattern_decisions,
    serialized_approved_pattern_item,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextApprovedPatternsSectionSerializationResult = (
    SerializedApprovedPatternsSection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SerializeContextApprovedPatternsSectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    approved_patterns_result: ContextApprovedPatternsSectionPlanningResult


class DeterministicContextApprovedPatternsSectionSerializer:
    """Project selected patterns and decisions one-to-one into a canonical section."""

    def serialize(
        self,
        request: SerializeContextApprovedPatternsSectionRequest,
    ) -> ContextApprovedPatternsSectionSerializationResult:
        source = request.approved_patterns_result
        if not isinstance(source, ApprovedPatternsSectionPlan):
            return source

        items = tuple(
            serialized_approved_pattern_item(decision, section_order)
            for section_order, decision in enumerate(
                selected_pattern_decisions(source),
                start=1,
            )
        )
        return SerializedApprovedPatternsSection(
            source_approved_patterns_plan=source,
            serializer_identity=CANONICAL_APPROVED_PATTERNS_SECTION_SERIALIZER_V1,
            section=ContextSectionIdentity.PATTERNS,
            items=items,
        )
