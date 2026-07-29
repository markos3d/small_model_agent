import json
from pathlib import Path

from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.domain.retrieval_candidate import (
    RetrievalCandidateIdentity,
    RetrievalCandidateSource,
)
from smc.domain.retrieval_explanation import RetrievalFailureReasonCode

EXPECTED = (
    Path(__file__).parents[1]
    / "fixtures/expected/phase3-repository-candidate-retrieval-failure-v1.json"
)


def test_versioned_repository_candidate_retrieval_failure_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    explainer = DeterministicRepositoryCandidateRetrievalFailureExplainer()

    results = [
        explainer.explain(
            ExplainRepositoryCandidateRetrievalFailureRequest(
                reason=RetrievalFailureReasonCode(case["reason"]),
                candidate_identity=(
                    RetrievalCandidateIdentity(
                        source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
                        value=case["candidate_identity"],
                    )
                    if case.get("candidate_identity") is not None
                    else None
                ),
                repository_relative_paths=tuple(
                    reversed(case.get("repository_relative_paths", ()))
                ),
            )
        ).model_dump(mode="json")
        for case in expected["cases"]
    ]

    assert results == [case["result"] for case in expected["cases"]]
