"""Render one complete context-section aggregation as exact independent JSON text."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.aggregate_context_sections import ContextSectionsAggregationResult
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_json import (
    CANONICAL_CONTEXT_JSON_RENDERER_V1,
    RenderedContextJson,
    canonical_context_json_text,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextJsonRenderingResult = (
    RenderedContextJson
    | RepositoryCandidateRetrievalFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryContextTokenEstimationFailure
)


class RenderContextJsonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    context_sections_result: ContextSectionsAggregationResult


class DeterministicContextJsonRenderer:
    """Project one successful aggregate or preserve its upstream failure."""

    def render(self, request: RenderContextJsonRequest) -> ContextJsonRenderingResult:
        source = request.context_sections_result
        if isinstance(source, RepositoryCandidateRetrievalFailure):
            return source
        if isinstance(source, RepositoryContextInputLoadingFailure):
            return source
        if isinstance(source, RepositoryContextTokenEstimationFailure):
            return source

        return RenderedContextJson(
            source_context_sections=source,
            renderer_identity=CANONICAL_CONTEXT_JSON_RENDERER_V1,
            media_type="application/json",
            text=canonical_context_json_text(source),
        )
