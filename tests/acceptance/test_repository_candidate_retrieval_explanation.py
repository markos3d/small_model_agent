import json
from pathlib import Path

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.explain_repository_candidates import (
    DeterministicRepositoryCandidateRetrievalExplainer,
)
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
EXPLANATION_EXPECTED = EXPECTED_ROOT / "phase3-repository-candidate-retrieval-explanation-v1.json"


def test_versioned_repository_candidate_retrieval_explanation_contract() -> None:
    expected = json.loads(EXPLANATION_EXPECTED.read_text(encoding="utf-8"))
    trace_fixture = json.loads(
        (EXPECTED_ROOT / expected["trace_fixture"]).read_text(encoding="utf-8")
    )
    rank_fixture = json.loads(
        (EXPECTED_ROOT / trace_fixture["rank_fixture"]).read_text(encoding="utf-8")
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

    explanation = DeterministicRepositoryCandidateRetrievalExplainer().explain(trace)
    stable_result = {
        "outcome": explanation.outcome.value,
        "stage_explanations": [
            stage.model_dump(mode="json") for stage in explanation.stage_explanations
        ],
        "ranked_included_candidates": [
            {
                "output": output.output.value,
                "reason": output.reason.value,
                "identity": (
                    output.decision.score_decision.filter_decision.candidate.identity.model_dump(
                        mode="json"
                    )
                ),
                "rank": output.decision.rank,
                "lexical_total": output.decision.score_decision.score.total
                if output.decision.score_decision.score is not None
                else None,
            }
            for output in explanation.ranked_included_candidates
        ],
        "excluded_candidates": [
            {
                "output": output.output.value,
                "reason": output.reason.value,
                "identity": (
                    output.decision.score_decision.filter_decision.candidate.identity.model_dump(
                        mode="json"
                    )
                ),
                "candidate_reasons": [
                    reason.model_dump(mode="json")
                    for reason in output.decision.score_decision.filter_decision.candidate.reasons
                ],
                "filter_reasons": [
                    reason.model_dump(mode="json")
                    for reason in output.decision.score_decision.filter_decision.reasons
                ],
                "score_disposition": output.decision.score_decision.disposition.value,
                "score_reason": output.decision.score_decision.reason.value,
                "rank_disposition": output.decision.disposition.value,
                "rank_reason": output.decision.reason.value,
                "rank": output.decision.rank,
            }
            for output in explanation.excluded_candidates
        ],
    }

    assert explanation.trace == trace
    assert (
        tuple(output.decision for output in explanation.ranked_included_candidates)
        == ranking.decisions[:2]
    )
    assert (
        tuple(output.decision for output in explanation.excluded_candidates)
        == ranking.decisions[2:]
    )
    assert stable_result == expected["result"]
