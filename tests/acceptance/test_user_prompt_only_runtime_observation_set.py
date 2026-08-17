import json
from pathlib import Path

from smc.domain.user_prompt_only_invocation_result import (
    UserPromptOnlyInvocationFailure,
    UserPromptOnlyInvocationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    AvailableElapsedTimeEvidence,
    AvailableRuntimeVersionEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    UnavailableElapsedTimeEvidence,
    UnavailableRuntimeVersionEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
)
from smc.domain.user_prompt_only_runtime_observation_set import (
    CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
    UserPromptOnlyRuntimeObservationSet,
)
from tests.unit.test_user_prompt_only_runtime_observation_set import (
    _attempt_set,
    _observation,
)

EXPECTED_ROOT = Path(__file__).parents[1] / "fixtures/expected"
DOCUMENT_EXPECTED = EXPECTED_ROOT / "phase5-benchmark-suite-json-v1.json"
OBSERVATION_SET_EXPECTED = EXPECTED_ROOT / "phase5-user-prompt-only-runtime-observation-set-v1.json"


def test_versioned_user_prompt_only_runtime_observation_set_contract() -> None:
    expected = json.loads(OBSERVATION_SET_EXPECTED.read_text(encoding="utf-8"))
    document_bytes_before = DOCUMENT_EXPECTED.read_bytes()
    attempt_set = _attempt_set()
    observations = tuple(_observation(attempt) for attempt in reversed(attempt_set.task_attempts))
    supplied_by_task_id = {
        observation.source_attempt.task_id: observation for observation in observations
    }

    observation_set = UserPromptOnlyRuntimeObservationSet(
        format_identity=CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1,
        source_attempt_set=attempt_set,
        observations=observations,
    )

    projection: dict[str, object] = {
        "format_identity": observation_set.format_identity.model_dump(mode="json"),
        "source_attempt_set_format_identity": attempt_set.format_identity.model_dump(mode="json"),
        "suite_id": attempt_set.source_suite.suite_id,
        "task_observations": [],
        "model_checkpoint": (
            attempt_set.task_attempts[
                0
            ].invocation_result.source_run_specification.runner_configuration.model_checkpoint.model_dump(
                mode="json"
            )
        ),
    }
    task_observations = projection["task_observations"]
    assert isinstance(task_observations, list)
    for observation in observation_set.observations:
        attempt = observation.source_attempt
        invocation_result = attempt.invocation_result
        item: dict[str, object] = {
            "task_id": attempt.task_id,
            "outcome": invocation_result.outcome,
        }
        version = observation.runtime_evidence.version_evidence
        tokens = observation.token_count_evidence
        if isinstance(invocation_result, UserPromptOnlyInvocationSuccess):
            assert isinstance(version, AvailableRuntimeVersionEvidence)
            assert isinstance(observation.elapsed_time_evidence, AvailableElapsedTimeEvidence)
            assert isinstance(tokens, AvailableTokenCountEvidence)
            assert isinstance(observation.termination_evidence, AvailableTerminationEvidence)
            item.update(
                {
                    "runtime_version": version.runtime_version,
                    "system_fingerprint": version.system_fingerprint,
                    "elapsed_time_ms": observation.elapsed_time_evidence.elapsed_time_ms,
                    "prompt_token_count": tokens.prompt_token_count,
                    "generated_token_count": tokens.generated_token_count,
                    "total_token_count": tokens.total_token_count,
                    "finish_reason": observation.termination_evidence.finish_reason,
                    "stop_reason": observation.termination_evidence.stop_reason,
                }
            )
        else:
            assert isinstance(invocation_result, UserPromptOnlyInvocationFailure)
            assert isinstance(version, UnavailableRuntimeVersionEvidence)
            assert isinstance(observation.elapsed_time_evidence, UnavailableElapsedTimeEvidence)
            assert isinstance(tokens, UnavailableTokenCountEvidence)
            assert isinstance(observation.termination_evidence, UnavailableTerminationEvidence)
            item.update(
                {
                    "runtime_version_unavailable_reason": version.reason,
                    "elapsed_time_unavailable_reason": observation.elapsed_time_evidence.reason,
                    "token_counts_unavailable_reason": tokens.reason,
                    "termination_unavailable_reason": observation.termination_evidence.reason,
                }
            )
        task_observations.append(item)

    assert projection == expected
    assert observation_set.source_attempt_set is attempt_set
    for attempt, observation in zip(
        attempt_set.task_attempts, observation_set.observations, strict=True
    ):
        supplied = supplied_by_task_id[attempt.task_id]
        assert observation is supplied
        assert observation.source_attempt is attempt
        assert observation.runtime_evidence is supplied.runtime_evidence
        assert observation.runtime_evidence.version_evidence is (
            supplied.runtime_evidence.version_evidence
        )
        assert observation.elapsed_time_evidence is supplied.elapsed_time_evidence
        assert observation.token_count_evidence is supplied.token_count_evidence
        assert observation.termination_evidence is supplied.termination_evidence
    assert DOCUMENT_EXPECTED.read_bytes() == document_bytes_before
