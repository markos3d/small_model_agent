"""Deterministic bounded selection over completed retrieval-flow results."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smc.application.run_repository_candidate_retrieval import (
    RepositoryCandidateRetrievalFlowResult,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalExplanation,
    RepositoryCandidateRetrievalFailure,
)
from smc.domain.retrieval_selection import RepositoryCandidateSelection

type RepositoryCandidateSelectionResult = (
    RepositoryCandidateSelection | RepositoryCandidateRetrievalFailure
)


class SelectRepositoryCandidatesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    retrieval: RepositoryCandidateRetrievalFlowResult
    maximum_included_candidates: int = Field(gt=0, strict=True)


class DeterministicRepositoryCandidateSelector:
    """Select a lexical-rank prefix without changing evidence or failures."""

    def select(
        self,
        request: SelectRepositoryCandidatesRequest,
    ) -> RepositoryCandidateSelectionResult:
        if isinstance(request.retrieval, RepositoryCandidateRetrievalFailure):
            return request.retrieval

        explanation = request.retrieval
        return self._select_explanation(
            explanation,
            maximum_included_candidates=request.maximum_included_candidates,
        )

    @staticmethod
    def _select_explanation(
        explanation: RepositoryCandidateRetrievalExplanation,
        *,
        maximum_included_candidates: int,
    ) -> RepositoryCandidateSelection:
        return RepositoryCandidateSelection(
            source_explanation=explanation,
            outcome=explanation.outcome,
            maximum_included_candidates=maximum_included_candidates,
            selected_ranked_candidates=explanation.ranked_included_candidates[
                :maximum_included_candidates
            ],
            excluded_candidates=explanation.excluded_candidates,
        )
