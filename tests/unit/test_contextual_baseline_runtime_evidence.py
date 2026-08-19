from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.execute_contextual_baseline_run import ContextualBaselineRunExecutor
from smc.application.prepare_agents_md_baseline_input import (
    DeterministicAgentsMdBaselineInputPreparer,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_contextual_baseline_run_specification import (
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.benchmark_suite_json_loading import BenchmarkSuiteJsonLoadSuccess
from smc.domain.contextual_baseline_execution_attempt_set import (
    CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1,
    ContextualBaselineExecutionAttemptSet,
    ContextualBaselineTaskExecutionAttempt,
)
from smc.domain.contextual_baseline_invocation_result import (
    ContextualBaselineInvocationSuccess,
)
from smc.domain.contextual_baseline_runtime_observation import (
    CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_V1,
    ContextualBaselineRuntimeObservation,
)
from smc.domain.contextual_baseline_runtime_observation_set import (
    CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1,
    ContextualBaselineRuntimeObservationSet,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from smc.domain.user_prompt_only_runtime_observation import (
    EvidenceAvailability,
    RuntimeVersionUnavailableReason,
    UnavailableRuntimeVersionEvidence,
)
from tests.unit.test_execute_contextual_baseline_run import _TestRunner
from tests.unit.test_prepare_agents_md_baseline_input import _content, _Source
from tests.unit.test_user_prompt_only_runtime_observation import (
    _elapsed,
    _runtime,
    _termination,
    _tokens,
)

FIXTURE = Path(__file__).parents[1] / "fixtures/expected/phase5-benchmark-suite-json-v1.json"
REVISION = "8" * 40


def _attempt_set(tmp_path: Path) -> ContextualBaselineExecutionAttemptSet:
    value = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for task in value["tasks"]:
        task["repository_version"] = REVISION
    path = tmp_path / "suite.json"
    path.write_text(
        json.dumps(value, ensure_ascii=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
        newline="",
    )
    loaded = ExplicitPathBenchmarkSuiteJsonLoader().load(path)
    assert isinstance(loaded, BenchmarkSuiteJsonLoadSuccess)
    decoding = loaded.decoding_result
    assert isinstance(decoding, BenchmarkSuiteJsonDecodingSuccess)
    attempts: list[ContextualBaselineTaskExecutionAttempt] = []
    for task in decoding.suite.tasks:
        prepared = DeterministicBenchmarkTaskPreparer().prepare(
            loaded, task.task_id, BenchmarkBaselineIdentity.AGENTS_MD
        )
        baseline = DeterministicAgentsMdBaselineInputPreparer(_Source(_content())).prepare(
            prepared, REVISION
        )
        specification = DeterministicContextualBaselineRunSpecificationPreparer().prepare(
            baseline, QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION
        )
        result = ContextualBaselineRunExecutor(_TestRunner()).execute(specification)
        assert isinstance(result, ContextualBaselineInvocationSuccess)
        attempts.append(
            ContextualBaselineTaskExecutionAttempt(task_id=task.task_id, invocation_result=result)
        )
    return ContextualBaselineExecutionAttemptSet(
        format_identity=CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1,
        source_suite=decoding.suite,
        task_attempts=tuple(reversed(attempts)),
    )


def _observation(
    attempt: ContextualBaselineTaskExecutionAttempt,
) -> ContextualBaselineRuntimeObservation:
    return ContextualBaselineRuntimeObservation(
        format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_V1,
        source_attempt=attempt,
        runtime_evidence=_runtime(),
        elapsed_time_evidence=_elapsed(),
        token_count_evidence=_tokens(),
        termination_evidence=_termination(),
    )


def test_attempt_and_observation_sets_canonicalize_complete_contextual_evidence(
    tmp_path: Path,
) -> None:
    attempts = _attempt_set(tmp_path)
    suite_ids = tuple(task.task_id for task in attempts.source_suite.tasks)
    assert tuple(attempt.task_id for attempt in attempts.task_attempts) == suite_ids
    observations = tuple(_observation(attempt) for attempt in attempts.task_attempts)

    result = ContextualBaselineRuntimeObservationSet(
        format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1,
        source_attempt_set=attempts,
        observations=tuple(reversed(observations)),
    )

    assert result.source_attempt_set is attempts
    assert tuple(item.source_attempt.task_id for item in result.observations) == suite_ids
    for attempt, observation in zip(attempts.task_attempts, result.observations, strict=True):
        assert observation.source_attempt is attempt


def test_attempt_set_rejects_missing_duplicate_and_disconnected_tasks(tmp_path: Path) -> None:
    attempts = _attempt_set(tmp_path)
    with pytest.raises(ValidationError, match="missing suite task"):
        ContextualBaselineExecutionAttemptSet(
            format_identity=CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1,
            source_suite=attempts.source_suite,
            task_attempts=attempts.task_attempts[:-1],
        )
    with pytest.raises(ValidationError, match="must be unique"):
        ContextualBaselineExecutionAttemptSet(
            format_identity=CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1,
            source_suite=attempts.source_suite,
            task_attempts=(attempts.task_attempts[0], attempts.task_attempts[0]),
        )


def test_observation_set_rejects_disconnected_and_missing_observations(tmp_path: Path) -> None:
    attempts = _attempt_set(tmp_path)
    observations = tuple(_observation(attempt) for attempt in attempts.task_attempts)
    with pytest.raises(ValidationError, match="missing attempt task"):
        ContextualBaselineRuntimeObservationSet(
            format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempts,
            observations=observations[:-1],
        )
    disconnected = observations[0].model_copy(
        update={"source_attempt": observations[0].source_attempt.model_copy(deep=True)}
    )
    with pytest.raises(ValidationError, match="preserve its supplied attempt"):
        ContextualBaselineRuntimeObservationSet(
            format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1,
            source_attempt_set=attempts,
            observations=(disconnected, *observations[1:]),
        )


def test_success_observation_rejects_failed_attempt_unavailability(tmp_path: Path) -> None:
    observation = _observation(_attempt_set(tmp_path).task_attempts[0])
    runtime = observation.runtime_evidence.model_copy(
        update={
            "version_evidence": UnavailableRuntimeVersionEvidence(
                availability=EvidenceAvailability.UNAVAILABLE,
                reason=RuntimeVersionUnavailableReason.UNAVAILABLE_DUE_TO_FAILED_ATTEMPT,
            )
        }
    )
    with pytest.raises(ValidationError, match="failed runtime evidence"):
        ContextualBaselineRuntimeObservation(
            format_identity=observation.format_identity,
            source_attempt=observation.source_attempt,
            runtime_evidence=runtime,
            elapsed_time_evidence=observation.elapsed_time_evidence,
            token_count_evidence=observation.token_count_evidence,
            termination_evidence=observation.termination_evidence,
        )
