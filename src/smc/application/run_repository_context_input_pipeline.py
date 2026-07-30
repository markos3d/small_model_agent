"""Deterministic coordination of the completed repository context-input pipeline."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smc.application.account_repository_context_input_tokens import (
    AccountRepositoryContextInputTokensRequest,
    DeterministicRepositoryContextInputTokenAccountant,
)
from smc.application.estimate_repository_context_input_tokens import (
    DeterministicRepositoryContextInputTokenEstimator,
    EstimateRepositoryContextInputTokensRequest,
)
from smc.application.load_repository_context_inputs import (
    DeterministicRepositoryContextInputLoader,
    LoadRepositoryContextInputsRequest,
)
from smc.application.plan_repository_context_inputs import (
    DeterministicRepositoryContextInputPlanner,
    PlanRepositoryContextInputsRequest,
)
from smc.application.ports.repository_context_content import RepositoryContextContentPort
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimatorPort,
)
from smc.application.run_repository_candidate_retrieval import (
    RepositoryCandidateRetrievalFlowResult,
)
from smc.application.select_repository_candidates import (
    DeterministicRepositoryCandidateSelector,
    SelectRepositoryCandidatesRequest,
)
from smc.application.select_repository_context_inputs import (
    DeterministicRepositoryContextInputSelector,
    RepositoryContextInputSelectionResult,
    SelectRepositoryContextInputsRequest,
)


class RunRepositoryContextInputPipelineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    retrieval: RepositoryCandidateRetrievalFlowResult
    maximum_included_candidates: int = Field(gt=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)


class DeterministicRepositoryContextInputPipelineCoordinator:
    """Compose existing stages without adding retrieval or budget decisions."""

    def __init__(
        self,
        content_reader: RepositoryContextContentPort,
        token_estimator: RepositoryContextTokenEstimatorPort,
    ) -> None:
        self._loader = DeterministicRepositoryContextInputLoader(content_reader)
        self._token_estimator = DeterministicRepositoryContextInputTokenEstimator(token_estimator)

    def run(
        self,
        request: RunRepositoryContextInputPipelineRequest,
    ) -> RepositoryContextInputSelectionResult:
        selection = DeterministicRepositoryCandidateSelector().select(
            SelectRepositoryCandidatesRequest(
                retrieval=request.retrieval,
                maximum_included_candidates=request.maximum_included_candidates,
            )
        )
        plan = DeterministicRepositoryContextInputPlanner().plan(
            PlanRepositoryContextInputsRequest(selection=selection)
        )
        loaded = self._loader.load(LoadRepositoryContextInputsRequest(plan=plan))
        estimated = self._token_estimator.estimate(
            EstimateRepositoryContextInputTokensRequest(loaded_inputs=loaded)
        )
        accounting = DeterministicRepositoryContextInputTokenAccountant().account(
            AccountRepositoryContextInputTokensRequest(
                estimated_inputs=estimated,
                maximum_context_tokens=request.maximum_context_tokens,
            )
        )
        return DeterministicRepositoryContextInputSelector().select(
            SelectRepositoryContextInputsRequest(accounting=accounting)
        )
