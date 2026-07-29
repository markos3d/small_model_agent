from __future__ import annotations

from copy import deepcopy

import pytest

from smc.application.generate_lexical_candidates import (
    DeterministicLexicalCandidateGenerator,
    GenerateLexicalCandidatesRequest,
)
from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalCandidateGenerationResult,
    LexicalRetrievalCandidate,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalExplanation,
    RepositoryCandidateRetrievalFailure,
    RetrievalFailureOutcomeCode,
    RetrievalFailureReasonCode,
)
from smc.domain.retrieval_trace import RetrievalTraceOutcomeCode


def _artifact(
    *,
    identity: str = "artifact-customer",
    path: str = "src/customer/customer.component.ts",
) -> RepositoryArtifact:
    return RepositoryArtifact.model_validate(
        {
            "id": identity,
            "path": path,
            "language": "typescript",
            "artifact_type": "angular_component",
            "classification": {
                "role": "production",
                "quality": "approved_candidate",
                "confidence": 1.0,
                "reasons": [{"code": "fixture", "path": path, "detail": "fixture"}],
            },
            "symbols": ["CustomerComponent"],
        }
    )


def test_coordinator_runs_complete_flow_and_preserves_valid_non_match_outcomes() -> None:
    coordinator = DeterministicRepositoryCandidateRetrievalCoordinator()

    matches = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Review customer component",
            artifacts=(_artifact(),),
            known_feature_modules=("customer",),
        )
    )
    empty_index = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Review customer component",
            artifacts=(),
        )
    )
    no_match = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Explain banana orchard",
            artifacts=(_artifact(),),
        )
    )

    assert isinstance(matches, RepositoryCandidateRetrievalExplanation)
    assert matches.outcome is RetrievalTraceOutcomeCode.MATCHES
    assert [output.decision.rank for output in matches.ranked_included_candidates] == [1]
    assert isinstance(empty_index, RepositoryCandidateRetrievalExplanation)
    assert empty_index.outcome is RetrievalTraceOutcomeCode.EMPTY_INDEX
    assert isinstance(no_match, RepositoryCandidateRetrievalExplanation)
    assert no_match.outcome is RetrievalTraceOutcomeCode.NO_MATCH


@pytest.mark.parametrize("text", ("", " Review customer component", "Review customer component "))
def test_coordinator_maps_only_invalid_task_text_to_input_failure(text: str) -> None:
    result = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=text, artifacts=(_artifact(),))
    )

    assert isinstance(result, RepositoryCandidateRetrievalFailure)
    assert result.outcome is RetrievalFailureOutcomeCode.FAILED
    assert result.reason is RetrievalFailureReasonCode.TASK_TEXT_INVALID
    assert result.evidence is None


def test_coordinator_maps_duplicate_artifact_identities_with_canonical_safe_evidence() -> None:
    result = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Review customer component",
            artifacts=(
                _artifact(path="src/customer/z.component.ts"),
                _artifact(path="src/customer/a.component.ts"),
            ),
        )
    )

    assert isinstance(result, RepositoryCandidateRetrievalFailure)
    assert result.reason is RetrievalFailureReasonCode.INDEXED_ARTIFACT_IDENTITIES_NOT_UNIQUE
    assert result.evidence is not None
    assert result.evidence.candidate_identity.value == "artifact-customer"
    assert result.evidence.repository_relative_paths == (
        "src/customer/a.component.ts",
        "src/customer/z.component.ts",
    )


class _AlteredCandidateGenerator(DeterministicLexicalCandidateGenerator):
    def __init__(self, *, identity: str | None = None, path: str | None = None) -> None:
        self._identity = identity
        self._path = path

    def generate(
        self,
        request: GenerateLexicalCandidatesRequest,
    ) -> LexicalCandidateGenerationResult:
        generated = super().generate(request)
        candidate_data = deepcopy(generated.candidates[0].model_dump())
        if self._identity is not None:
            candidate_data["identity"]["value"] = self._identity
        if self._path is not None:
            candidate_data["provenance"]["path"] = self._path
        candidate = LexicalRetrievalCandidate.model_validate(candidate_data)
        return LexicalCandidateGenerationResult(
            outcome=CandidateGenerationOutcome.MATCHES,
            query_terms=generated.query_terms,
            candidates=(candidate,),
        )


@pytest.mark.parametrize(
    ("generator", "reason", "paths"),
    (
        (
            _AlteredCandidateGenerator(identity="artifact-missing"),
            RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING,
            ("src/customer/customer.component.ts",),
        ),
        (
            _AlteredCandidateGenerator(path="src/customer/other.component.ts"),
            RetrievalFailureReasonCode.CANDIDATE_PROVENANCE_MISMATCH,
            (
                "src/customer/customer.component.ts",
                "src/customer/other.component.ts",
            ),
        ),
    ),
)
def test_coordinator_maps_candidate_reconciliation_failures_without_diagnostics(
    generator: DeterministicLexicalCandidateGenerator,
    reason: RetrievalFailureReasonCode,
    paths: tuple[str, ...],
) -> None:
    coordinator = DeterministicRepositoryCandidateRetrievalCoordinator(
        candidate_generator=generator
    )

    result = coordinator.retrieve(
        RunRepositoryCandidateRetrievalRequest(
            text="Review customer component",
            artifacts=(_artifact(),),
        )
    )

    assert isinstance(result, RepositoryCandidateRetrievalFailure)
    assert result.reason is reason
    assert result.evidence is not None
    assert result.evidence.repository_relative_paths == paths
    serialized = result.model_dump_json()
    assert "Traceback" not in serialized
    assert "C:\\" not in serialized


def test_coordinator_does_not_reclassify_an_unrepresented_input_error() -> None:
    with pytest.raises(ValueError, match="known feature modules"):
        DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
            RunRepositoryCandidateRetrievalRequest(
                text="Review customer component",
                artifacts=(_artifact(),),
                known_feature_modules=(" invalid ",),
            )
        )
