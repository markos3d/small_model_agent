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
from smc.application.rank_repository_candidates import (
    DeterministicRepositoryCandidateLexicalRanker,
)
from smc.application.score_repository_candidates import (
    DeterministicRepositoryCandidateLexicalScorer,
)
from smc.domain.artifact import RepositoryArtifact

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
RANK_EXPECTED = EXPECTED_ROOT / "phase3-repository-candidate-lexical-ranking-v1.json"


def test_versioned_repository_candidate_lexical_ranking_contract() -> None:
    expected = json.loads(RANK_EXPECTED.read_text(encoding="utf-8"))
    score_fixture = json.loads(
        (EXPECTED_ROOT / expected["score_fixture"]).read_text(encoding="utf-8")
    )
    filter_fixture = json.loads(
        (EXPECTED_ROOT / score_fixture["filter_fixture"]).read_text(encoding="utf-8")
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
            artifacts=tuple(reversed(artifacts)),
        )
    )
    filtered = DeterministicRepositoryCandidateFilter().filter(
        FilterRepositoryCandidatesRequest(
            classification=classification,
            generation=generation,
            artifacts=artifacts,
        )
    )
    scored = DeterministicRepositoryCandidateLexicalScorer().score(filtered)

    result = DeterministicRepositoryCandidateLexicalRanker().rank(scored)
    stable_result = {
        "source_outcome": result.source_outcome.value,
        "decisions": [
            {
                "identity": (
                    decision.score_decision.filter_decision.candidate.identity.model_dump(
                        mode="json"
                    )
                ),
                "path": decision.score_decision.filter_decision.candidate.provenance.path,
                "filter_disposition": (decision.score_decision.filter_decision.disposition.value),
                "score_disposition": decision.score_decision.disposition.value,
                "lexical_total": (
                    None
                    if decision.score_decision.score is None
                    else decision.score_decision.score.total
                ),
                "rank_disposition": decision.disposition.value,
                "reason": decision.reason.value,
                "rank": decision.rank,
                "tie_breaker": (
                    None if decision.tie_breaker is None else decision.tie_breaker.value
                ),
            }
            for decision in result.decisions
        ],
    }

    assert stable_result == expected["result"]
