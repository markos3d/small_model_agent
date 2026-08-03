"""Aggregate one complete serialized source chain into canonical section order."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.serialize_context_approved_patterns_section import (
    ContextApprovedPatternsSectionSerializationResult,
)
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_patterns import SerializedApprovedPatternsSection
from smc.domain.context_sections import (
    CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1,
    AggregatedContextSections,
    serialized_context_sections,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextSectionsAggregationResult = (
    AggregatedContextSections
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class AggregateContextSectionsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    approved_patterns_section_result: ContextApprovedPatternsSectionSerializationResult


class DeterministicContextSectionsAggregator:
    """Expose exact existing serialized sections without reconstructing them."""

    def aggregate(
        self,
        request: AggregateContextSectionsRequest,
    ) -> ContextSectionsAggregationResult:
        source = request.approved_patterns_section_result
        if not isinstance(source, SerializedApprovedPatternsSection):
            return source

        return AggregatedContextSections(
            source_approved_patterns_section=source,
            aggregation_identity=CANONICAL_CONTEXT_SECTIONS_AGGREGATION_V1,
            sections=serialized_context_sections(source),
        )
