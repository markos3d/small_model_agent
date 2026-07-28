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
from smc.application.trace_repository_candidates import (
    DeterministicRepositoryCandidateRetrievalTracer,
    TraceRepositoryCandidatesRequest,
)
from smc.domain.artifact import RepositoryArtifact

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
TRACE_EXPECTED = EXPECTED_ROOT / "phase3-repository-candidate-retrieval-trace-v1.json"


def test_versioned_repository_candidate_retrieval_trace_contract() -> None:
    expected = json.loads(TRACE_EXPECTED.read_text(encoding="utf-8"))
    rank_fixture = json.loads(
        (EXPECTED_ROOT / expected["rank_fixture"]).read_text(encoding="utf-8")
    )
    score_fixture = json.loads(
        (EXPECTED_ROOT / rank_fixture["score_fixture"]).read_text(encoding="utf-8")
    )
    filter_fixture = json.loads(
        (EXPECTED_ROOT / score_fixture["filter_fixture"]).read_text(encoding="utf-8")
    )
    candidate_fixture = json.loads(
        (EXPECTED_ROOT / filter_fixture["candidate_fixture"]).read_text(encoding="utf-8")
    )
    classification_fixture = json.loads(
        (EXPECTED_ROOT / expected["classification_fixture"]).read_text(encoding="utf-8")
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
    filtering = DeterministicRepositoryCandidateFilter().filter(
        FilterRepositoryCandidatesRequest(
            classification=classification,
            generation=generation,
            artifacts=artifacts,
        )
    )
    scoring = DeterministicRepositoryCandidateLexicalScorer().score(filtering)
    ranking = DeterministicRepositoryCandidateLexicalRanker().rank(scoring)

    trace = DeterministicRepositoryCandidateRetrievalTracer().trace(
        TraceRepositoryCandidatesRequest(
            classification=classification,
            candidate_generation=generation,
            hard_filtering=filtering,
            lexical_scoring=scoring,
            lexical_ranking=ranking,
        )
    )
    stable_result = {
        "outcome": trace.outcome.value,
        "stages": [stage.model_dump(mode="json") for stage in trace.stages],
        "query_terms": list(trace.candidate_generation.query_terms),
        "decisions": [
            {
                "identity": (
                    decision.score_decision.filter_decision.candidate.identity.model_dump(
                        mode="json"
                    )
                ),
                "candidate_reason_codes": [
                    reason.code.value
                    for reason in decision.score_decision.filter_decision.candidate.reasons
                ],
                "filter_disposition": (decision.score_decision.filter_decision.disposition.value),
                "filter_reason_codes": [
                    reason.code.value for reason in decision.score_decision.filter_decision.reasons
                ],
                "score_disposition": decision.score_decision.disposition.value,
                "score_reason": decision.score_decision.reason.value,
                "lexical_total": (
                    None
                    if decision.score_decision.score is None
                    else decision.score_decision.score.total
                ),
                "rank_disposition": decision.disposition.value,
                "rank_reason": decision.reason.value,
                "rank": decision.rank,
                "tie_breaker": (
                    None if decision.tie_breaker is None else decision.tie_breaker.value
                ),
            }
            for decision in trace.lexical_ranking.decisions
        ],
    }

    assert trace.classification.model_dump(mode="json") == classification_fixture["classification"]
    assert stable_result == expected["result"]
