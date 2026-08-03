"""Render one complete context-section aggregation as exact Unicode Markdown."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.aggregate_context_sections import ContextSectionsAggregationResult
from smc.domain.context_input import (
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
)
from smc.domain.context_markdown import (
    CANONICAL_CONTEXT_MARKDOWN_RENDERER_V1,
    RenderedContextMarkdown,
    canonical_context_markdown_text,
)
from smc.domain.context_sections import AggregatedContextSections
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type ContextMarkdownRenderingResult = (
    RenderedContextMarkdown
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class RenderContextMarkdownRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    context_sections_result: ContextSectionsAggregationResult


class DeterministicContextMarkdownRenderer:
    """Project one successful aggregate or preserve its upstream failure."""

    def render(self, request: RenderContextMarkdownRequest) -> ContextMarkdownRenderingResult:
        source = request.context_sections_result
        if not isinstance(source, AggregatedContextSections):
            return source

        return RenderedContextMarkdown(
            source_context_sections=source,
            renderer_identity=CANONICAL_CONTEXT_MARKDOWN_RENDERER_V1,
            media_type="text/markdown",
            text=canonical_context_markdown_text(source),
        )
