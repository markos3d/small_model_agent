"""Deterministic end-to-end repository context-input application use case."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from smc.application.ports.repository_context_content import RepositoryContextContentPort
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimatorPort,
)
from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.application.run_repository_context_input_pipeline import (
    DeterministicRepositoryContextInputPipelineCoordinator,
    RunRepositoryContextInputPipelineRequest,
)
from smc.application.select_repository_context_inputs import (
    RepositoryContextInputSelectionResult,
)
from smc.domain.artifact import RepositoryArtifact


class RunRepositoryContextInputUseCaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str
    artifacts: tuple[RepositoryArtifact, ...]
    known_feature_modules: tuple[str, ...] = ()
    maximum_included_candidates: int = Field(gt=0, strict=True)
    maximum_context_tokens: int = Field(gt=0, strict=True)


class DeterministicRepositoryContextInputUseCase:
    """Compose lexical retrieval with the existing context-input pipeline."""

    def __init__(
        self,
        content_reader: RepositoryContextContentPort,
        token_estimator: RepositoryContextTokenEstimatorPort,
        *,
        retrieval_coordinator: DeterministicRepositoryCandidateRetrievalCoordinator | None = None,
    ) -> None:
        self._retrieval = (
            retrieval_coordinator or DeterministicRepositoryCandidateRetrievalCoordinator()
        )
        self._pipeline = DeterministicRepositoryContextInputPipelineCoordinator(
            content_reader,
            token_estimator,
        )

    def run(
        self,
        request: RunRepositoryContextInputUseCaseRequest,
    ) -> RepositoryContextInputSelectionResult:
        retrieval = self._retrieval.retrieve(
            RunRepositoryCandidateRetrievalRequest(
                text=request.text,
                artifacts=request.artifacts,
                known_feature_modules=request.known_feature_modules,
            )
        )
        return self._pipeline.run(
            RunRepositoryContextInputPipelineRequest(
                retrieval=retrieval,
                maximum_included_candidates=request.maximum_included_candidates,
                maximum_context_tokens=request.maximum_context_tokens,
            )
        )
