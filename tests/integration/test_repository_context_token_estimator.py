from smc.adapters.repository_context_token_estimator import (
    UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1,
    Utf8BytesRepositoryContextTokenEstimator,
)
from smc.application.ports.repository_context_token_estimator import (
    RepositoryContextTokenEstimateRequest,
)
from smc.domain.retrieval_candidate import RetrievalCandidateIdentity


def test_versioned_utf8_byte_estimator_is_exact_and_preserves_evidence() -> None:
    request = RepositoryContextTokenEstimateRequest(
        candidate_identity=RetrievalCandidateIdentity(
            source="repository_artifact",
            value="artifact-customer",
        ),
        relative_path="src/customer.ts",
        input_order=2,
        content="abc🙂",
    )

    result = Utf8BytesRepositoryContextTokenEstimator().estimate(request)

    assert result.estimator_identity == UTF8_BYTES_CEILING_DIVIDED_BY_FOUR_V1
    assert result.candidate_identity == request.candidate_identity
    assert result.relative_path == request.relative_path
    assert result.input_order == request.input_order
    assert result.content == request.content
    assert result.estimated_tokens == 2


def test_versioned_utf8_byte_estimator_returns_zero_for_empty_content() -> None:
    request = RepositoryContextTokenEstimateRequest(
        candidate_identity=RetrievalCandidateIdentity(
            source="repository_artifact",
            value="artifact-empty",
        ),
        relative_path="src/empty.ts",
        input_order=1,
        content="",
    )

    result = Utf8BytesRepositoryContextTokenEstimator().estimate(request)

    assert result.estimated_tokens == 0
