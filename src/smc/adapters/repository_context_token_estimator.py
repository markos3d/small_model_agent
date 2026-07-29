from __future__ import annotations

from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimate,
    RepositoryContextTokenEstimateRequest,
)
from smc.domain.context_input import RepositoryContextTokenEstimatorIdentity

UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1 = RepositoryContextTokenEstimatorIdentity(
    name="utf8_bytes_ceiling_divided_by_four",
    version=1,
)


class Utf8BytesRepositoryContextTokenEstimator:
    """Estimate tokens as ceil(UTF-8 byte length / 4) under a versioned contract."""

    @property
    def identity(self) -> RepositoryContextTokenEstimatorIdentity:
        return UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1

    def estimate(
        self,
        request: RepositoryContextTokenEstimateRequest,
    ) -> RepositoryContextTokenEstimate:
        byte_count = len(request.content.encode("utf-8"))
        return RepositoryContextTokenEstimate(
            estimator_identity=self.identity,
            candidate_identity=request.candidate_identity,
            relative_path=request.relative_path,
            input_order=request.input_order,
            content=request.content,
            estimated_tokens=(byte_count + 3) // 4,
        )
