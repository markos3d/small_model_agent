import pytest
from pydantic import ValidationError

from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.domain.retrieval_candidate import (
    RetrievalCandidateIdentity,
    RetrievalCandidateSource,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalFailure,
    RepositoryCandidateRetrievalFailureEvidence,
    RetrievalFailureCode,
    RetrievalFailureOutcomeCode,
    RetrievalFailureReasonCode,
)
from smc.domain.retrieval_trace import RetrievalTraceOutcomeCode, RetrievalTraceStageCode


def _identity(value: str = "artifact-customer") -> RetrievalCandidateIdentity:
    return RetrievalCandidateIdentity(
        source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
        value=value,
    )


@pytest.mark.parametrize(
    ("reason", "expected_failure", "expected_stage", "expected_explanation"),
    (
        (
            RetrievalFailureReasonCode.TASK_TEXT_INVALID,
            RetrievalFailureCode.INVALID_RETRIEVAL_INPUT,
            RetrievalTraceStageCode.TASK_CLASSIFICATION,
            "task input did not satisfy the deterministic retrieval contract",
        ),
        (
            RetrievalFailureReasonCode.INDEXED_ARTIFACT_IDENTITIES_NOT_UNIQUE,
            RetrievalFailureCode.INVALID_RETRIEVAL_INPUT,
            RetrievalTraceStageCode.LEXICAL_CANDIDATE_GENERATION,
            "indexed repository artifacts did not have unique identities",
        ),
        (
            RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING,
            RetrievalFailureCode.INCONSISTENT_RETRIEVAL_EVIDENCE,
            RetrievalTraceStageCode.REPOSITORY_CANDIDATE_HARD_FILTERING,
            "candidate identity did not resolve to an indexed repository artifact",
        ),
        (
            RetrievalFailureReasonCode.CANDIDATE_PROVENANCE_MISMATCH,
            RetrievalFailureCode.INCONSISTENT_RETRIEVAL_EVIDENCE,
            RetrievalTraceStageCode.REPOSITORY_CANDIDATE_HARD_FILTERING,
            "candidate provenance did not match the indexed repository artifact",
        ),
    ),
)
def test_failure_explanation_uses_closed_canonical_contract(
    reason: RetrievalFailureReasonCode,
    expected_failure: RetrievalFailureCode,
    expected_stage: RetrievalTraceStageCode,
    expected_explanation: str,
) -> None:
    requires_evidence = reason is not RetrievalFailureReasonCode.TASK_TEXT_INVALID
    request = ExplainRepositoryCandidateRetrievalFailureRequest(
        reason=reason,
        candidate_identity=_identity() if requires_evidence else None,
        repository_relative_paths=(
            ("src/customer/customer.component.ts",) if requires_evidence else ()
        ),
    )

    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(request)

    assert failure.outcome is RetrievalFailureOutcomeCode.FAILED
    assert failure.failure is expected_failure
    assert failure.stage is expected_stage
    assert failure.reason is reason
    assert failure.explanation == expected_explanation
    assert (failure.evidence is not None) is requires_evidence
    assert failure.outcome.value not in {
        RetrievalTraceOutcomeCode.EMPTY_INDEX.value,
        RetrievalTraceOutcomeCode.NO_MATCH.value,
    }


def test_failure_explanation_preserves_only_safe_canonical_evidence() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.CANDIDATE_PROVENANCE_MISMATCH,
            candidate_identity=_identity(),
            repository_relative_paths=(
                "src/customer/index.ts",
                "src/customer/customer.component.ts",
            ),
        )
    )

    assert failure.evidence == RepositoryCandidateRetrievalFailureEvidence(
        candidate_identity=_identity(),
        repository_relative_paths=(
            "src/customer/customer.component.ts",
            "src/customer/index.ts",
        ),
    )
    serialized = failure.model_dump_json()
    assert "Traceback" not in serialized
    assert "C:\\" not in serialized


@pytest.mark.parametrize(
    "paths",
    (
        ("C:/workspace/customer.ts",),
        ("/workspace/customer.ts",),
        ("../customer.ts",),
        ("src\\customer.ts",),
    ),
)
def test_failure_explanation_rejects_non_repository_relative_evidence(
    paths: tuple[str, ...],
) -> None:
    with pytest.raises(ValidationError, match="normalized repository-relative paths"):
        DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
            ExplainRepositoryCandidateRetrievalFailureRequest(
                reason=RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING,
                candidate_identity=_identity(),
                repository_relative_paths=paths,
            )
        )


def test_failure_contract_rejects_altered_fields_and_evidence_disagreement() -> None:
    failure = DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING,
            candidate_identity=_identity(),
            repository_relative_paths=("src/customer/customer.component.ts",),
        )
    )

    with pytest.raises(ValidationError):
        failure.reason = RetrievalFailureReasonCode.TASK_TEXT_INVALID
    with pytest.raises(ValidationError, match="canonical reason contract"):
        RepositoryCandidateRetrievalFailure(
            **{
                **failure.model_dump(),
                "stage": RetrievalTraceStageCode.REPOSITORY_CANDIDATE_LEXICAL_SCORING,
            }
        )
    with pytest.raises(ValidationError, match="canonical reason contract"):
        RepositoryCandidateRetrievalFailure(
            **{
                **failure.model_dump(),
                "explanation": "OSError: C:\\private\\secret",
            }
        )
    with pytest.raises(ValidationError, match="evidence must agree"):
        RepositoryCandidateRetrievalFailure(
            **{
                **failure.model_dump(),
                "evidence": None,
            }
        )
    with pytest.raises(ValidationError, match="evidence must agree"):
        RepositoryCandidateRetrievalFailure(
            outcome=RetrievalFailureOutcomeCode.FAILED,
            failure=RetrievalFailureCode.INVALID_RETRIEVAL_INPUT,
            stage=RetrievalTraceStageCode.TASK_CLASSIFICATION,
            reason=RetrievalFailureReasonCode.TASK_TEXT_INVALID,
            explanation="task input did not satisfy the deterministic retrieval contract",
            evidence=failure.evidence,
        )


def test_failure_request_requires_complete_structured_evidence() -> None:
    with pytest.raises(ValueError, match="requires identity and repository-relative paths"):
        ExplainRepositoryCandidateRetrievalFailureRequest(
            reason=RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING,
            candidate_identity=_identity(),
        )
    with pytest.raises(ValidationError, match="evidence must agree"):
        DeterministicRepositoryCandidateRetrievalFailureExplainer().explain(
            ExplainRepositoryCandidateRetrievalFailureRequest(
                reason=RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING,
            )
        )
