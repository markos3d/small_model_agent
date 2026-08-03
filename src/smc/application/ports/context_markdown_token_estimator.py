"""Application seam for estimating one exact rendered Markdown context."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.context_markdown import RenderedContextMarkdown
from smc.domain.context_markdown_accounting import ContextMarkdownTokenEstimatorIdentity


@dataclass(frozen=True)
class ContextMarkdownTokenEstimateRequest:
    """The exact complete rendered Markdown supplied to an estimator."""

    source_rendered_context: RenderedContextMarkdown


@dataclass(frozen=True)
class ContextMarkdownTokenEstimate:
    """Estimator-returned identity, source evidence, and possible estimate."""

    estimator_identity: ContextMarkdownTokenEstimatorIdentity
    source_rendered_context: RenderedContextMarkdown
    estimated_tokens: int | None


class ContextMarkdownTokenEstimatorPort(Protocol):
    @property
    def identity(self) -> ContextMarkdownTokenEstimatorIdentity: ...

    def estimate(
        self,
        request: ContextMarkdownTokenEstimateRequest,
    ) -> ContextMarkdownTokenEstimate: ...
