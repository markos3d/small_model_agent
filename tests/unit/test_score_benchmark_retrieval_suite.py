import pytest
from pydantic import ValidationError

from smc.application.score_benchmark_retrieval_suite import (
    DeterministicBenchmarkSuiteRetrievalScorer,
)
from smc.domain.benchmark_observation_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
    BenchmarkRetrievalObservationSet,
    BenchmarkTaskRetrievalObservation,
)
from smc.domain.benchmark_retrieval import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
    EXACT_BENCHMARK_RETRIEVAL_SCORER_V1,
    BenchmarkRetrievalObservation,
)
from smc.domain.benchmark_score_set import (
    CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1,
    BenchmarkRetrievalScoreSet,
    BenchmarkTaskRetrievalScore,
)
from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_task import (
    CANONICAL_BENCHMARK_TASK_V1,
    BenchmarkExpectedEvidence,
    BenchmarkTask,
    BenchmarkTaskCategory,
)


def _task(task_id: str) -> BenchmarkTask:
    return BenchmarkTask(
        format_identity=CANONICAL_BENCHMARK_TASK_V1,
        task_id=task_id,
        category=BenchmarkTaskCategory.BUG_INVESTIGATION,
        prompt=f"Investigate {task_id}.",
        repository_version=f"commit-{task_id}",
        expected_evidence=BenchmarkExpectedEvidence(
            required_artifact_paths=(f"src/{task_id}.ts", f"src/{task_id}.service.ts"),
            forbidden_artifact_paths=(f"fixtures/{task_id}.mock.ts",),
            required_knowledge_ids=(f"RULE-{task_id}",),
            required_pattern_ids=(f"pattern-{task_id}",),
        ),
    )


def _observation_set() -> BenchmarkRetrievalObservationSet:
    second = _task("task-b")
    first = _task("task-a")
    suite = BenchmarkSuite(
        format_identity=CANONICAL_BENCHMARK_SUITE_V1,
        suite_id="phase5-core",
        tasks=(second, first),
    )
    bindings = tuple(
        BenchmarkTaskRetrievalObservation(
            task_id=task.task_id,
            observation=BenchmarkRetrievalObservation(
                format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
                artifact_paths=(
                    f"fixtures/{task.task_id}.mock.ts",
                    f"src/{task.task_id}.ts",
                ),
                knowledge_ids=(f"RULE-{task.task_id}",),
                approved_pattern_ids=(),
            ),
        )
        for task in reversed(suite.tasks)
    )
    return BenchmarkRetrievalObservationSet(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_SET_V1,
        source_suite=suite,
        task_observations=bindings,
    )


def test_scores_every_pair_in_canonical_order_and_preserves_exact_evidence() -> None:
    observation_set = _observation_set()

    result = DeterministicBenchmarkSuiteRetrievalScorer().score(observation_set)

    assert result.source_observation_set is observation_set
    assert tuple(item.task_id for item in result.task_scores) == ("task-a", "task-b")
    for task, observation_binding, score_binding in zip(
        observation_set.source_suite.tasks,
        observation_set.task_observations,
        result.task_scores,
        strict=True,
    ):
        assert score_binding.score.scorer_identity == EXACT_BENCHMARK_RETRIEVAL_SCORER_V1
        assert score_binding.score.source_task is task
        assert score_binding.score.source_observation is observation_binding.observation
        assert score_binding.score.selected_file_precision.model_dump(mode="python") == {
            "numerator_count": 1,
            "denominator_count": 2,
            "numerator_identities": (f"src/{task.task_id}.ts",),
            "denominator_identities": (
                f"fixtures/{task.task_id}.mock.ts",
                f"src/{task.task_id}.ts",
            ),
        }
        assert score_binding.score.required_artifact_recall.denominator_count == 2
        assert score_binding.score.forbidden_artifact_inclusion.numerator_count == 1
        assert score_binding.score.required_knowledge_inclusion.numerator_count == 1
        assert score_binding.score.approved_pattern_inclusion.model_dump(mode="python") == {
            "numerator_count": 0,
            "denominator_count": 1,
            "numerator_identities": (),
            "denominator_identities": (f"pattern-{task.task_id}",),
        }
    with pytest.raises(ValidationError):
        result.task_scores = ()


def test_score_set_rejects_wrong_format_coverage_and_source_continuity() -> None:
    observation_set = _observation_set()
    result = DeterministicBenchmarkSuiteRetrievalScorer().score(observation_set)
    values = {
        "format_identity": CANONICAL_BENCHMARK_RETRIEVAL_SCORE_SET_V1,
        "source_observation_set": observation_set,
        "task_scores": result.task_scores,
    }

    with pytest.raises(ValidationError, match="supported format identity"):
        BenchmarkRetrievalScoreSet.model_validate(
            {
                **values,
                "format_identity": {
                    "name": "canonical_benchmark_retrieval_score_set",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError, match="cover suite task IDs exactly once"):
        BenchmarkRetrievalScoreSet(**{**values, "task_scores": result.task_scores[:1]})

    wrong_task_score = BenchmarkTaskRetrievalScore(
        task_id="task-a",
        score=result.task_scores[1].score.model_copy(
            update={"source_task": observation_set.source_suite.tasks[0]}
        ),
    )
    with pytest.raises(ValidationError, match="preserve its task observation"):
        BenchmarkRetrievalScoreSet(
            **{**values, "task_scores": (wrong_task_score, result.task_scores[1])}
        )
    with pytest.raises(ValidationError):
        BenchmarkRetrievalScoreSet.model_validate({**values, "unknown": "rejected"})
