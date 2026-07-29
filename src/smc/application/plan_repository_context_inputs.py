"""Metadata-only context-input planning over ranked candidate selections."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.select_repository_candidates import (
    RepositoryCandidateSelectionResult,
)
from smc.domain.context_input import (
    RepositoryContextInputPlan,
    repository_context_input,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from smc.domain.retrieval_selection import RepositoryCandidateSelection

type RepositoryContextInputPlanningResult = (
    RepositoryContextInputPlan | RepositoryCandidateRetrievalFailure
)


class PlanRepositoryContextInputsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    selection: RepositoryCandidateSelectionResult


class DeterministicRepositoryContextInputPlanner:
    """Project selected candidates to ordered metadata without changing failures."""

    def plan(
        self,
        request: PlanRepositoryContextInputsRequest,
    ) -> RepositoryContextInputPlanningResult:
        if isinstance(request.selection, RepositoryCandidateRetrievalFailure):
            return request.selection

        return self._plan_selection(request.selection)

    @staticmethod
    def _plan_selection(
        selection: RepositoryCandidateSelection,
    ) -> RepositoryContextInputPlan:
        return RepositoryContextInputPlan(
            source_selection=selection,
            outcome=selection.outcome,
            planned_inputs=tuple(
                repository_context_input(candidate)
                for candidate in selection.selected_ranked_candidates
            ),
            excluded_candidates=selection.excluded_candidates,
        )
