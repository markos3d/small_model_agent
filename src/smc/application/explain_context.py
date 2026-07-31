"""Expose a complete canonical context as structured explanation evidence."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.serialize_context import ContextSerializationResult
from smc.domain.context import SerializedContext
from smc.domain.context_explanation import (
    CANONICAL_CONTEXT_EXPLAINER_V1,
    ContextExplanation,
)
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextExplanationResult = (
    ContextExplanation
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class ExplainContextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    context_result: ContextSerializationResult


class DeterministicContextExplainer:
    """Establish an explanation boundary without changing canonical evidence."""

    def explain(self, request: ExplainContextRequest) -> ContextExplanationResult:
        source = request.context_result
        if not isinstance(source, SerializedContext):
            return source

        return ContextExplanation(
            explainer_identity=CANONICAL_CONTEXT_EXPLAINER_V1,
            source_context=source,
        )
