import pytest
from pydantic import ValidationError

from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalCandidateGenerationResult,
    LexicalCandidateReason,
    LexicalCandidateReasonCode,
    LexicalEvidenceField,
    LexicalEvidenceMatch,
    LexicalRetrievalCandidate,
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
    RetrievalCandidateSource,
)


def _candidate(identifier: str = "artifact-1") -> LexicalRetrievalCandidate:
    return LexicalRetrievalCandidate(
        identity=RetrievalCandidateIdentity(
            source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
            value=identifier,
        ),
        provenance=RepositoryArtifactProvenance(
            path=f"src/{identifier}.ts",
            artifact_type="angular_component",
            language="typescript",
            symbols=("CustomerComponent",),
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


def test_candidate_contract_is_immutable_and_normalized() -> None:
    candidate = _candidate()

    assert candidate.provenance.symbols == ("CustomerComponent",)
    with pytest.raises(ValidationError):
        candidate.provenance.path = "other.ts"


def test_candidate_reasons_require_canonical_order() -> None:
    first = LexicalCandidateReason(
        code=LexicalCandidateReasonCode.ARTIFACT_TARGET_TOKEN_MATCH,
        matches=(
            LexicalEvidenceMatch(
                term="component",
                fields=(LexicalEvidenceField.ARTIFACT_TYPE,),
            ),
        ),
        detail="target",
    )
    second = LexicalCandidateReason(
        code=LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH,
        matches=(
            LexicalEvidenceMatch(
                term="customer",
                fields=(LexicalEvidenceField.PATH,),
            ),
        ),
        detail="task",
    )

    with pytest.raises(ValidationError, match="deterministic ordering"):
        LexicalRetrievalCandidate(
            identity=_candidate().identity,
            provenance=_candidate().provenance,
            reasons=(second, first),
        )


def test_result_outcome_and_candidate_presence_must_agree() -> None:
    with pytest.raises(ValidationError, match="requires at least one"):
        LexicalCandidateGenerationResult(
            outcome=CandidateGenerationOutcome.MATCHES,
            query_terms=("customer",),
        )

    with pytest.raises(ValidationError, match="cannot contain candidates"):
        LexicalCandidateGenerationResult(
            outcome=CandidateGenerationOutcome.NO_MATCH,
            query_terms=("customer",),
            candidates=(_candidate(),),
        )


def test_result_rejects_non_deterministic_candidate_order() -> None:
    with pytest.raises(ValidationError, match="deterministic identity ordering"):
        LexicalCandidateGenerationResult(
            outcome=CandidateGenerationOutcome.MATCHES,
            query_terms=("customer",),
            candidates=(_candidate("artifact-2"), _candidate("artifact-1")),
        )


def test_lexical_terms_must_be_single_normalized_tokens() -> None:
    with pytest.raises(ValidationError, match="one normalized alphanumeric token"):
        LexicalEvidenceMatch(
            term="customer table",
            fields=(LexicalEvidenceField.PATH,),
        )

    with pytest.raises(ValidationError, match="one normalized alphanumeric token"):
        LexicalCandidateGenerationResult(
            outcome=CandidateGenerationOutcome.NO_MATCH,
            query_terms=("customer-table",),
        )
