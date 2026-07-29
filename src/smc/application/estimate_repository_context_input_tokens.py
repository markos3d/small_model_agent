"""Deterministic token estimation over successful loaded repository inputs."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.load_repository_context_inputs import (
    RepositoryContextInputLoadingResult,
)
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimate,
    RepositoryContextTokenEstimateRequest,
    RepositoryContextTokenEstimatorPort,
)
from smc.domain.context_input import (
    EstimatedRepositoryContextInputs,
    LoadedRepositoryContextInput,
    LoadedRepositoryContextInputs,
    RepositoryContextInputLoadingFailure,
    RepositoryContextTokenEstimationFailure,
    RepositoryContextTokenEstimationFailureCode,
    RepositoryContextTokenEstimatorIdentity,
    estimated_repository_context_input,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure

type RepositoryContextTokenEstimationResult = (
    EstimatedRepositoryContextInputs
    | RepositoryContextTokenEstimationFailure
    | RepositoryContextInputLoadingFailure
    | RepositoryCandidateRetrievalFailure
)


class EstimateRepositoryContextInputTokensRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    loaded_inputs: RepositoryContextInputLoadingResult


class DeterministicRepositoryContextInputTokenEstimator:
    """Estimate every loaded input in order or return the first closed failure."""

    def __init__(self, estimator: RepositoryContextTokenEstimatorPort) -> None:
        self._estimator = estimator

    def estimate(
        self,
        request: EstimateRepositoryContextInputTokensRequest,
    ) -> RepositoryContextTokenEstimationResult:
        if isinstance(
            request.loaded_inputs,
            RepositoryContextInputLoadingFailure | RepositoryCandidateRetrievalFailure,
        ):
            return request.loaded_inputs

        return self._estimate_loaded_inputs(request.loaded_inputs, self._estimator)

    @staticmethod
    def _estimate_loaded_inputs(
        loaded_inputs: LoadedRepositoryContextInputs,
        estimator: RepositoryContextTokenEstimatorPort,
    ) -> EstimatedRepositoryContextInputs | RepositoryContextTokenEstimationFailure:
        estimator_identity = estimator.identity
        estimated = []
        for input_order, loaded_input in enumerate(loaded_inputs.loaded_inputs, start=1):
            result = estimator.estimate(
                RepositoryContextTokenEstimateRequest(
                    candidate_identity=loaded_input.candidate_identity,
                    relative_path=loaded_input.provenance.path,
                    input_order=input_order,
                    content=loaded_input.content,
                )
            )
            failure = _validate_estimate(
                result,
                estimator_identity=estimator_identity,
                loaded_input=loaded_input,
                input_order=input_order,
            )
            if failure is not None:
                return RepositoryContextTokenEstimationFailure(
                    source_loaded_inputs=loaded_inputs,
                    estimator_identity=estimator_identity,
                    failed_input=loaded_input,
                    input_order=input_order,
                    failure=failure,
                )
            assert result.estimated_tokens is not None
            estimated.append(
                estimated_repository_context_input(
                    loaded_input,
                    estimator_identity,
                    input_order,
                    result.estimated_tokens,
                )
            )

        return EstimatedRepositoryContextInputs(
            source_loaded_inputs=loaded_inputs,
            estimator_identity=estimator_identity,
            outcome=loaded_inputs.outcome,
            estimated_inputs=tuple(estimated),
            excluded_candidates=loaded_inputs.excluded_candidates,
        )


def _validate_estimate(
    result: RepositoryContextTokenEstimate,
    *,
    estimator_identity: RepositoryContextTokenEstimatorIdentity,
    loaded_input: LoadedRepositoryContextInput,
    input_order: int,
) -> RepositoryContextTokenEstimationFailureCode | None:
    if result.estimator_identity != estimator_identity:
        return RepositoryContextTokenEstimationFailureCode.INCONSISTENT_ESTIMATOR_IDENTITY
    if result.candidate_identity != loaded_input.candidate_identity:
        return RepositoryContextTokenEstimationFailureCode.INCONSISTENT_CANDIDATE_IDENTITY
    if result.relative_path != loaded_input.provenance.path:
        return RepositoryContextTokenEstimationFailureCode.INCONSISTENT_PATH_EVIDENCE
    if result.input_order != input_order:
        return RepositoryContextTokenEstimationFailureCode.INCONSISTENT_ORDER_EVIDENCE
    if result.content != loaded_input.content:
        return RepositoryContextTokenEstimationFailureCode.INCONSISTENT_CONTENT_EVIDENCE
    if result.estimated_tokens is None:
        return RepositoryContextTokenEstimationFailureCode.MISSING_ESTIMATE
    if isinstance(result.estimated_tokens, bool) or not isinstance(result.estimated_tokens, int):
        return RepositoryContextTokenEstimationFailureCode.INVALID_ESTIMATE
    if result.estimated_tokens < 0:
        return RepositoryContextTokenEstimationFailureCode.NEGATIVE_ESTIMATE
    return None
