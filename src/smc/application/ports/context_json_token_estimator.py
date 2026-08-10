"""Application seam for estimating one exact rendered JSON context."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.context_json import RenderedContextJson
from smc.domain.context_json_accounting import ContextJsonTokenEstimatorIdentity


@dataclass(frozen=True)
class ContextJsonTokenEstimateRequest:
    """The exact complete rendered JSON supplied to an estimator."""

    source_rendered_context: RenderedContextJson


@dataclass(frozen=True)
class ContextJsonTokenEstimate:
    """Estimator-returned identity, source evidence, and possible estimate."""

    estimator_identity: ContextJsonTokenEstimatorIdentity
    source_rendered_context: RenderedContextJson
    estimated_tokens: int | None


class ContextJsonTokenEstimatorPort(Protocol):
    @property
    def identity(self) -> ContextJsonTokenEstimatorIdentity: ...

    def estimate(
        self,
        request: ContextJsonTokenEstimateRequest,
    ) -> ContextJsonTokenEstimate: ...
