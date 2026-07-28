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
from smc.application.score_repository_candidates import (
    DeterministicRepositoryCandidateLexicalScorer,
)
from smc.domain.artifact import RepositoryArtifact

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
SCORE_EXPECTED = EXPECTED_ROOT / "phase3-repository-candidate-lexical-scoring-v1.json"


def test_versioned_repository_candidate_lexical_scoring_contract() -> None:
    expected = json.loads(SCORE_EXPECTED.read_text(encoding="utf-8"))
    filter_fixture = json.loads(
        (EXPECTED_ROOT / expected["filter_fixture"]).read_text(encoding="utf-8")
    )
    candidate_fixture = json.loads(
        (EXPECTED_ROOT / filter_fixture["candidate_fixture"]).read_text(encoding="utf-8")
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
    filtered = DeterministicRepositoryCandidateFilter().filter(
        FilterRepositoryCandidatesRequest(
            classification=classification,
            generation=generation,
            artifacts=tuple(reversed(artifacts)),
        )
    )

    result = DeterministicRepositoryCandidateLexicalScorer().score(filtered)
    stable_result = {
        "source_outcome": result.source_outcome.value,
        "decisions": [
            {
                "identity": decision.filter_decision.candidate.identity.model_dump(mode="json"),
                "path": decision.filter_decision.candidate.provenance.path,
                "filter_disposition": decision.filter_decision.disposition.value,
                "score_disposition": decision.disposition.value,
                "reason": decision.reason.value,
                "score": (
                    None
                    if decision.score is None
                    else {
                        "total": decision.score.total,
                        "components": [
                            {
                                "code": component.code.value,
                                "source_reason": component.source_reason.value,
                                "unit_weight": component.unit_weight,
                                "evidence_count": component.evidence_count,
                                "points": component.points,
                            }
                            for component in decision.score.components
                        ],
                    }
                ),
            }
            for decision in result.decisions
        ],
    }

    assert stable_result == expected["result"]
