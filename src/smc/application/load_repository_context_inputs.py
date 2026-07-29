"""Deterministic full-content loading over successful repository input plans."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.plan_repository_context_inputs import (
    RepositoryContextInputPlanningResult,
)
from smc.application.ports.repository_context_content import (
    RepositoryContextContentFailure,
    RepositoryContextContentPort,
)
from smc.domain.context_input import (
    LoadedRepositoryContextInputs,
    RepositoryContextInputLoadFailureCode,
    RepositoryContextInputLoadingFailure,
    RepositoryContextInputPlan,
    loaded_repository_context_input,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryContextInputLoadingResult = (
    LoadedRepositoryContextInputs
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class LoadRepositoryContextInputsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    plan: RepositoryContextInputPlanningResult


class DeterministicRepositoryContextInputLoader:
    """Load every planned path in order or return the first closed failure."""

    def __init__(self, content_reader: RepositoryContextContentPort) -> None:
        self._content_reader = content_reader

    def load(
        self,
        request: LoadRepositoryContextInputsRequest,
    ) -> RepositoryContextInputLoadingResult:
        if isinstance(request.plan, RepositoryCandidateRetrievalFailure):
            return request.plan

        return self._load_plan(request.plan, self._content_reader)

    @staticmethod
    def _load_plan(
        plan: RepositoryContextInputPlan,
        content_reader: RepositoryContextContentPort,
    ) -> LoadedRepositoryContextInputs | RepositoryContextInputLoadingFailure:
        loaded = []
        for planned_input in plan.planned_inputs:
            read_result = content_reader.read(planned_input.provenance.path)
            if read_result.relative_path != planned_input.provenance.path:
                return RepositoryContextInputLoadingFailure(
                    source_plan=plan,
                    failed_input=planned_input,
                    failure=RepositoryContextInputLoadFailureCode.INCONSISTENT_PATH_EVIDENCE,
                )
            if isinstance(read_result, RepositoryContextContentFailure):
                return RepositoryContextInputLoadingFailure(
                    source_plan=plan,
                    failed_input=planned_input,
                    failure=read_result.failure,
                )
            loaded.append(loaded_repository_context_input(planned_input, read_result.text))

        return LoadedRepositoryContextInputs(
            source_plan=plan,
            outcome=plan.outcome,
            loaded_inputs=tuple(loaded),
            excluded_candidates=plan.excluded_candidates,
        )
