"""Serialize exact repository excerpts into one canonical section representation."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.excerpt_repository_evidence_files import (
    RepositoryEvidenceExcerptingResult,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.repository_evidence import (
    CANONICAL_REPOSITORY_EVIDENCE_SECTION_SERIALIZER_V1,
    RepositoryEvidenceExcerptPlan,
    SerializedRepositoryEvidenceSection,
    serialized_repository_evidence_item,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryEvidenceSerializationResult = (
    SerializedRepositoryEvidenceSection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SerializeRepositoryEvidenceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    excerpt_result: RepositoryEvidenceExcerptingResult


class DeterministicRepositoryEvidenceSerializer:
    """Project every excerpt into one exact, ordered repository-evidence section."""

    def serialize(
        self,
        request: SerializeRepositoryEvidenceRequest,
    ) -> RepositoryEvidenceSerializationResult:
        source = request.excerpt_result
        if not isinstance(source, RepositoryEvidenceExcerptPlan):
            return source

        items = tuple(
            serialized_repository_evidence_item(excerpt, section_order)
            for section_order, excerpt in enumerate(source.excerpts, start=1)
        )
        serialized_tokens = sum(item.estimated_tokens for item in items)
        return SerializedRepositoryEvidenceSection(
            source_excerpt_plan=source,
            serializer_identity=CANONICAL_REPOSITORY_EVIDENCE_SECTION_SERIALIZER_V1,
            section=ContextSectionIdentity.REPOSITORY_EVIDENCE,
            estimator_identity=source.estimator_identity,
            maximum_tokens=source.maximum_tokens,
            maximum_context_tokens=source.maximum_context_tokens,
            repository_evidence_capacity_tokens=source.repository_evidence_capacity_tokens,
            planned_representation_tokens=source.planned_representation_tokens,
            excerpt_tokens=source.excerpt_tokens,
            items=items,
            serialized_tokens=serialized_tokens,
            remaining_repository_evidence_tokens=(
                source.repository_evidence_capacity_tokens - serialized_tokens
            ),
        )
