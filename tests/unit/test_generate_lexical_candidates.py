import pytest

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.generate_lexical_candidates import (
    DeterministicLexicalCandidateGenerator,
    GenerateLexicalCandidatesRequest,
)
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalCandidateReasonCode,
    LexicalEvidenceField,
)


def _artifact(
    identifier: str,
    path: str,
    artifact_type: str,
    *,
    language: str | None = None,
    symbols: tuple[str, ...] = (),
    role: ArtifactRole = ArtifactRole.PRODUCTION,
    quality: ArtifactQuality = ArtifactQuality.NEUTRAL,
) -> RepositoryArtifact:
    return RepositoryArtifact(
        id=identifier,
        path=path,
        language=language,
        artifact_type=artifact_type,
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=1.0,
            reasons=(EvidenceSignal(code="fixture", path=path, detail="test artifact"),),
        ),
        symbols=symbols,
    )


def _request(
    text: str,
    artifacts: tuple[RepositoryArtifact, ...],
    modules: tuple[str, ...] = ("customer", "orders"),
) -> GenerateLexicalCandidatesRequest:
    classification = RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(text=text, known_feature_modules=modules)
    )
    return GenerateLexicalCandidatesRequest(
        text=text,
        classification=classification,
        artifacts=artifacts,
    )


def test_generates_explicit_lexical_evidence_in_identity_order() -> None:
    artifacts = (
        _artifact(
            "artifact-service",
            "src/main/java/example/customer/CustomerService.java",
            "spring_service",
            language="java",
            symbols=("CustomerService",),
        ),
        _artifact(
            "artifact-component",
            "src/app/customer/customer-table.component.ts",
            "angular_component",
            language="typescript",
            symbols=("CustomerTableComponent",),
        ),
    )

    result = DeterministicLexicalCandidateGenerator().generate(
        _request("Add server-side filtering to the customer table.", artifacts)
    )

    assert result.outcome is CandidateGenerationOutcome.MATCHES
    assert [candidate.identity.value for candidate in result.candidates] == [
        "artifact-component",
        "artifact-service",
    ]
    component = result.candidates[0]
    assert {reason.code for reason in component.reasons} == set(LexicalCandidateReasonCode)
    task_reason = next(
        reason
        for reason in component.reasons
        if reason.code is LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH
    )
    assert [(match.term, match.fields) for match in task_reason.matches] == [
        ("customer", (LexicalEvidenceField.PATH, LexicalEvidenceField.SYMBOL)),
        ("table", (LexicalEvidenceField.PATH, LexicalEvidenceField.SYMBOL)),
    ]


def test_token_boundaries_prevent_substring_false_matches() -> None:
    artifact = _artifact(
        "artifact-custom",
        "src/app/custom/customization.ts",
        "typescript_source",
        language="typescript",
        symbols=("Customization",),
    )

    result = DeterministicLexicalCandidateGenerator().generate(
        _request("Review customer behavior", (artifact,), ("customer",))
    )

    assert result.outcome is CandidateGenerationOutcome.NO_MATCH
    assert result.candidates == ()


def test_camel_case_and_path_separators_are_normalized_to_token_boundaries() -> None:
    artifact = _artifact(
        "artifact-customer-table",
        "src/customer-table.ts",
        "typescript_source",
        symbols=("CustomerTable",),
    )

    result = DeterministicLexicalCandidateGenerator().generate(
        _request("Review customer table", (artifact,))
    )

    assert result.outcome is CandidateGenerationOutcome.MATCHES
    reason = next(
        item
        for item in result.candidates[0].reasons
        if item.code is LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH
    )
    assert [match.term for match in reason.matches] == ["customer", "table"]


def test_empty_index_and_no_match_are_distinct_outcomes() -> None:
    generator = DeterministicLexicalCandidateGenerator()
    empty = generator.generate(_request("Review customer component", ()))
    no_match = generator.generate(
        _request(
            "Review customer component",
            (
                _artifact(
                    "artifact-orders",
                    "config/orders/invoice.yaml",
                    "configuration",
                ),
            ),
        )
    )

    assert empty.outcome is CandidateGenerationOutcome.EMPTY_INDEX
    assert no_match.outcome is CandidateGenerationOutcome.NO_MATCH


def test_candidate_generation_does_not_filter_mock_or_forbidden_artifacts() -> None:
    artifact = _artifact(
        "artifact-mock",
        "src/app/customer/customer.mock.ts",
        "typescript_source",
        role=ArtifactRole.MOCK,
        quality=ArtifactQuality.FORBIDDEN,
    )

    result = DeterministicLexicalCandidateGenerator().generate(
        _request("Review customer behavior", (artifact,), ("customer",))
    )

    assert result.outcome is CandidateGenerationOutcome.MATCHES
    assert result.candidates[0].identity.value == "artifact-mock"


@pytest.mark.parametrize("text", ["", " padded", "padded "])
def test_invalid_task_text_is_rejected(text: str) -> None:
    classification = RuleFirstTaskClassifier().classify(ClassifyTaskRequest(text="Review customer"))
    with pytest.raises(ValueError, match="task text"):
        GenerateLexicalCandidatesRequest(
            text=text,
            classification=classification,
            artifacts=(),
        )


def test_duplicate_indexed_artifact_identities_are_rejected() -> None:
    artifact = _artifact("artifact-1", "src/customer.ts", "typescript_source")
    with pytest.raises(ValueError, match="unique identities"):
        _request("Review customer", (artifact, artifact))
