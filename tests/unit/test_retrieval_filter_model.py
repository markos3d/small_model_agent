import pytest
from pydantic import ValidationError

from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalCandidateReason,
    LexicalCandidateReasonCode,
    LexicalEvidenceField,
    LexicalEvidenceMatch,
    LexicalRetrievalCandidate,
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
    RetrievalCandidateSource,
)
from smc.domain.retrieval_filter import (
    CandidateFilterDisposition,
    CandidateFilterReason,
    CandidateFilterReasonCode,
    RepositoryCandidateFilterDecision,
    RepositoryCandidateFilterResult,
)


def _candidate(identifier: str) -> LexicalRetrievalCandidate:
    return LexicalRetrievalCandidate(
        identity=RetrievalCandidateIdentity(
            source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
            value=identifier,
        ),
        provenance=RepositoryArtifactProvenance(
            path=f"src/{identifier}.ts",
            artifact_type="typescript_source",
        ),
        reasons=(
            LexicalCandidateReason(
                code=LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH,
                matches=(
                    LexicalEvidenceMatch(
                        term="customer",
                        fields=(LexicalEvidenceField.PATH,),
                    ),
                ),
                detail="matched",
            ),
        ),
    )


def _reason(code: CandidateFilterReasonCode) -> CandidateFilterReason:
    return CandidateFilterReason(code=code, values=("production",), detail="policy result")


def _decision(identifier: str) -> RepositoryCandidateFilterDecision:
    return RepositoryCandidateFilterDecision(
        candidate=_candidate(identifier),
        disposition=CandidateFilterDisposition.INCLUDED,
        reasons=(_reason(CandidateFilterReasonCode.PRODUCTION_ROLE_ALLOWED),),
    )


def test_filter_contract_is_immutable_and_normalizes_reason_values() -> None:
    reason = CandidateFilterReason(
        code=CandidateFilterReasonCode.SAFETY_EVIDENCE_NOT_ALLOWED,
        values=("mock_path", "deprecated_path"),
        detail="unsafe",
    )

    assert reason.values == ("deprecated_path", "mock_path")
    with pytest.raises(ValidationError):
        reason.detail = "changed"


def test_disposition_must_agree_with_closed_reason_codes() -> None:
    with pytest.raises(ValidationError, match="must agree"):
        RepositoryCandidateFilterDecision(
            candidate=_candidate("artifact-1"),
            disposition=CandidateFilterDisposition.INCLUDED,
            reasons=(_reason(CandidateFilterReasonCode.ROLE_NOT_ALLOWED),),
        )

    with pytest.raises(ValidationError, match="must agree"):
        RepositoryCandidateFilterDecision(
            candidate=_candidate("artifact-1"),
            disposition=CandidateFilterDisposition.EXCLUDED,
            reasons=(_reason(CandidateFilterReasonCode.PRODUCTION_ROLE_ALLOWED),),
        )


def test_result_requires_canonical_unique_decisions() -> None:
    with pytest.raises(ValidationError, match="deterministic candidate ordering"):
        RepositoryCandidateFilterResult(
            source_outcome=CandidateGenerationOutcome.MATCHES,
            decisions=(_decision("artifact-2"), _decision("artifact-1")),
        )

    with pytest.raises(ValidationError, match="unique candidate identities"):
        RepositoryCandidateFilterResult(
            source_outcome=CandidateGenerationOutcome.MATCHES,
            decisions=(_decision("artifact-1"), _decision("artifact-1")),
        )


def test_source_outcome_and_decision_presence_must_agree() -> None:
    with pytest.raises(ValidationError, match="requires filter decisions"):
        RepositoryCandidateFilterResult(source_outcome=CandidateGenerationOutcome.MATCHES)

    with pytest.raises(ValidationError, match="cannot have filter decisions"):
        RepositoryCandidateFilterResult(
            source_outcome=CandidateGenerationOutcome.NO_MATCH,
            decisions=(_decision("artifact-1"),),
        )
