import json
from pathlib import Path

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.generate_lexical_candidates import (
    DeterministicLexicalCandidateGenerator,
    GenerateLexicalCandidatesRequest,
)
from smc.domain.artifact import RepositoryArtifact

EXPECTED = (
    Path(__file__).parents[1] / "fixtures/expected/phase3-lexical-candidate-generation-v1.json"
)


def test_versioned_lexical_candidate_generation_contract() -> None:
    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    classification = RuleFirstTaskClassifier().classify(
        ClassifyTaskRequest(
            text=expected["task"],
            known_feature_modules=tuple(expected["known_feature_modules"]),
        )
    )
    artifacts = tuple(
        RepositoryArtifact.model_validate(artifact) for artifact in expected["artifacts"]
    )

    result = DeterministicLexicalCandidateGenerator().generate(
        GenerateLexicalCandidatesRequest(
            text=expected["task"],
            classification=classification,
            artifacts=artifacts,
        )
    )

    assert result.model_dump(mode="json") == expected["result"]
