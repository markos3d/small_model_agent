import json
from pathlib import Path

from smc.application.score_benchmark_retrieval_suite import (
    DeterministicBenchmarkSuiteRetrievalScorer,
)
from smc.domain.benchmark_observation_set import BenchmarkRetrievalObservationSet
from smc.domain.benchmark_score_set import CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
OBSERVATION_SET_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-observation-set-v1.json"
SCORE_SET_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-retrieval-score-set-v1.json"


def test_versioned_in_memory_benchmark_retrieval_score_set_contract() -> None:
    observation_fixture = json.loads(OBSERVATION_SET_EXPECTED.read_text(encoding="utf-8"))
    expected = json.loads(SCORE_SET_EXPECTED.read_text(encoding="utf-8"))
    observation_set = BenchmarkRetrievalObservationSet.model_validate(
        observation_fixture["observation_set"]
    )

    result = DeterministicBenchmarkSuiteRetrievalScorer().score(observation_set)

    assert expected["score_set_contract"] == (
        CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1.model_dump(mode="json")
    )
    assert result.format_identity == CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1
    assert result.source_observation_set is observation_set
    for task, observation, task_score in zip(
        observation_set.source_suite.tasks,
        observation_set.task_observations,
        result.task_scores,
        strict=True,
    ):
        assert task_score.score.source_task is task
        assert task_score.score.source_observation is observation.observation
    assert [
        {
            "task_id": item.task_id,
            "scorer_identity": item.score.scorer_identity.model_dump(mode="json"),
            "selected_file_precision": item.score.selected_file_precision.model_dump(mode="json"),
            "required_artifact_recall": item.score.required_artifact_recall.model_dump(mode="json"),
            "forbidden_artifact_inclusion": item.score.forbidden_artifact_inclusion.model_dump(
                mode="json"
            ),
            "required_knowledge_inclusion": item.score.required_knowledge_inclusion.model_dump(
                mode="json"
            ),
            "approved_pattern_inclusion": item.score.approved_pattern_inclusion.model_dump(
                mode="json"
            ),
        }
        for item in result.task_scores
    ] == expected["task_scores"]
