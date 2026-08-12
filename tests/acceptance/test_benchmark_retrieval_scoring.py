import json
from pathlib import Path

from smc.application.score_benchmark_retrieval import (
    DeterministicBenchmarkRetrievalScorer,
)
from smc.domain.benchmark_retrieval import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
    EXACT_BENCHMARK_RETRIEVAL_SCORER_V1,
    BenchmarkRetrievalObservation,
)
from smc.domain.benchmark_task import BenchmarkTask

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
TASK_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-task-v1.json"
SCORE_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-retrieval-scoring-v1.json"


def test_versioned_benchmark_retrieval_scoring_contract() -> None:
    task_expected = json.loads(TASK_EXPECTED.read_text(encoding="utf-8"))
    expected = json.loads(SCORE_EXPECTED.read_text(encoding="utf-8"))
    task = BenchmarkTask.model_validate(task_expected["task"])
    observation = BenchmarkRetrievalObservation.model_validate(expected["observation"])

    result = DeterministicBenchmarkRetrievalScorer().score(task, observation)

    assert expected["observation_contract"] == (
        CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1.model_dump(mode="json")
    )
    assert expected["scorer_contract"] == EXACT_BENCHMARK_RETRIEVAL_SCORER_V1.model_dump(
        mode="json"
    )
    assert result.source_task is task
    assert result.source_observation is observation
    assert {
        "scorer_identity": result.scorer_identity.model_dump(mode="json"),
        "selected_file_precision": result.selected_file_precision.model_dump(mode="json"),
        "required_artifact_recall": result.required_artifact_recall.model_dump(mode="json"),
        "forbidden_artifact_inclusion": result.forbidden_artifact_inclusion.model_dump(mode="json"),
        "required_knowledge_inclusion": result.required_knowledge_inclusion.model_dump(mode="json"),
        "approved_pattern_inclusion": result.approved_pattern_inclusion.model_dump(mode="json"),
    } == expected["score"]
