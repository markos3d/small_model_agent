"""Serialize planned repository warnings into one canonical structured section."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.plan_repository_warnings_section import (
    RepositoryWarningsSectionPlanningResult,
)
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.repository_evidence import (
    CANONICAL_REPOSITORY_WARNINGS_SECTION_SERIALIZER_V1,
    RepositoryWarningsSectionPlan,
    SerializedRepositoryWarningsSection,
    serialized_repository_warning_item,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryWarningsSerializationResult = (
    SerializedRepositoryWarningsSection
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class SerializeRepositoryWarningsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    warnings_result: RepositoryWarningsSectionPlanningResult


class DeterministicRepositoryWarningsSerializer:
    """Project every planned warning into one exact, ordered structured section."""

    def serialize(
        self,
        request: SerializeRepositoryWarningsRequest,
    ) -> RepositoryWarningsSerializationResult:
        source = request.warnings_result
        if not isinstance(source, RepositoryWarningsSectionPlan):
            return source

        items = tuple(
            serialized_repository_warning_item(warning, section_order)
            for section_order, warning in enumerate(source.warnings, start=1)
        )
        return SerializedRepositoryWarningsSection(
            source_warnings_plan=source,
            serializer_identity=CANONICAL_REPOSITORY_WARNINGS_SECTION_SERIALIZER_V1,
            section=ContextSectionIdentity.WARNINGS,
            items=items,
        )
