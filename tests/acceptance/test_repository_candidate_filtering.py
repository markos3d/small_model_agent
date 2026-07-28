import json
from pathlib import Path

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.filter_repository_candidates import (
    DeterministicRepositoryCandidateFilter,
    FilterRepositoryCandidatesRequest,
)
from smc.application.generate_lexical_candidates import (
    DeterministicLexicalCandidateGenerator,
    GenerateLexicalCandidatesRequest,
)
from smc.domain.artifact import RepositoryArtifact

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
FILTER_EXPECTED = EXPECTED_ROOT / "phase3-repository-candidate-hard-filtering-v1.json"


def test_versioned_repository_candidate_hard_filtering_contract() -> None:
    expected = json.loads(FILTER_EXPECTED.read_text(encoding="utf-8"))
    candidate_fixture = json.loads(
        (EXPECTED_ROOT / expected["candidate_fixture"]).read_text(encoding="utf-8")
    )
    classification = RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(
            text=candidate_fixture["task"],
            known_feature_modules=tuple(candidate_fixture["known_feature_modules"]),
        )
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(artifact) for artifact in candidate_fixture["artifacts"]
    )
    generation = DeterministicLexicalCandidateGenerator().generate(
        GenerateLexicalCandidatesRequest(
            text=candidate_fixture["task"],
            classification=classification,
            artifacts=artifacts,
        )
    )

    result = DeterministicRepositoryCandidateFilter().filter(
        FilterRepositoryCandidatesRequest(
            classification=classification,
            generation=generation,
            artifacts=tuple(reversed(artifacts)),
        )
    )
    stable_result = {
        "source_outcome": result.source_outcome.value,
        "decisions": [
            {
                "identity": decision.candidate.identity.model_dump(mode="json"),
                "path": decision.candidate.provenance.path,
                "lexical_reason_codes": [
                    reason.code.value for reason in decision.candidate.reasons
                ],
                "disposition": decision.disposition.value,
                "filter_reasons": [
                    {
                        "code": reason.code.value,
                        "values": list(reason.values),
                        "detail": reason.detail,
                    }
                    for reason in decision.reasons
                ],
            }
            for decision in result.decisions
        ],
    }

    assert stable_result == expected["result"]
