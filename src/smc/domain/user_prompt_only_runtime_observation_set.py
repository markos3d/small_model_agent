"""Closed Phase 5 contract for task-keyed user-prompt-only runtime observations."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.benchmark_task import CANONICAL_BENCHMARK_TASK_V1
from smc.domain.user_prompt_only_execution_attempt_set import (
    CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1,
    UserPromptOnlyExecutionAttemptSet,
    validate_canonical_user_prompt_only_execution_attempt,
)
from smc.domain.user_prompt_only_runtime_observation import (
    UserPromptOnlyRuntimeObservation,
    validate_canonical_user_prompt_only_runtime_observation,
)


class UserPromptOnlyRuntimeObservationSetFormatIdentity(BaseModel):
    """Stable name and version of the runtime-observation-set contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1 = (
    UserPromptOnlyRuntimeObservationSetFormatIdentity(
        name="canonical_user_prompt_only_runtime_observation_set",
        version=1,
    )
)


class UserPromptOnlyRuntimeObservationSet(BaseModel):
    """Exactly one unchanged runtime observation per supplied execution attempt."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: UserPromptOnlyRuntimeObservationSetFormatIdentity
    source_attempt_set: InstanceOf[UserPromptOnlyExecutionAttemptSet]
    observations: tuple[InstanceOf[UserPromptOnlyRuntimeObservation], ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_contract(self) -> UserPromptOnlyRuntimeObservationSet:
        _validate_user_prompt_only_runtime_observation_set(self, canonicalize=True)
        return self


def validate_canonical_user_prompt_only_runtime_observation_set(
    observation_set: UserPromptOnlyRuntimeObservationSet,
) -> None:
    """Fail closed unless the set retains one exact canonical observation per attempt."""

    _validate_user_prompt_only_runtime_observation_set(observation_set, canonicalize=False)


def _validate_user_prompt_only_runtime_observation_set(
    observation_set: UserPromptOnlyRuntimeObservationSet,
    *,
    canonicalize: bool,
) -> None:

    if observation_set.format_identity != CANONICAL_USER_PROMPT_ONLY_RUNTIME_OBSERVATION_SET_V1:
        raise ValueError("runtime observation set requires the supported format identity")

    _validate_canonical_source_attempt_set(observation_set.source_attempt_set)
    attempt_task_ids = tuple(
        attempt.task_id for attempt in observation_set.source_attempt_set.task_attempts
    )
    observation_task_ids = tuple(
        observation.source_attempt.task_id for observation in observation_set.observations
    )
    if len(set(observation_task_ids)) != len(observation_task_ids):
        raise ValueError("runtime observation set task IDs must be unique")
    if set(observation_task_ids).difference(attempt_task_ids):
        raise ValueError("runtime observation set contains unknown task IDs")
    if set(attempt_task_ids).difference(observation_task_ids):
        raise ValueError("runtime observation set is missing execution-attempt task IDs")

    observations_by_task_id = {
        observation.source_attempt.task_id: observation
        for observation in observation_set.observations
    }
    canonical_observations = tuple(observations_by_task_id[task_id] for task_id in attempt_task_ids)
    for attempt, observation in zip(
        observation_set.source_attempt_set.task_attempts,
        canonical_observations,
        strict=True,
    ):
        validate_canonical_user_prompt_only_runtime_observation(observation)
        if observation.source_attempt is not attempt:
            raise ValueError(
                "runtime observation set must preserve the matching supplied execution attempt"
            )

    if not canonicalize and observation_set.observations != canonical_observations:
        raise ValueError("runtime observation set requires canonical observation order")
    if canonicalize:
        object.__setattr__(observation_set, "observations", canonical_observations)


def _validate_canonical_source_attempt_set(
    source_attempt_set: UserPromptOnlyExecutionAttemptSet,
) -> None:
    if source_attempt_set.format_identity != CANONICAL_USER_PROMPT_ONLY_EXECUTION_ATTEMPT_SET_V1:
        raise ValueError("runtime observation set requires a canonical execution attempt set")

    source_suite = source_attempt_set.source_suite
    if source_suite.format_identity != CANONICAL_BENCHMARK_SUITE_V1:
        raise ValueError("runtime observation set requires a canonical execution attempt set")
    suite_tasks = source_suite.tasks
    suite_task_ids = tuple(task.task_id for task in suite_tasks)
    if (
        len(set(suite_task_ids)) != len(suite_task_ids)
        or suite_task_ids != tuple(sorted(suite_task_ids))
        or any(task.format_identity != CANONICAL_BENCHMARK_TASK_V1 for task in suite_tasks)
    ):
        raise ValueError("runtime observation set requires a canonical execution attempt set")

    task_attempts = source_attempt_set.task_attempts
    if tuple(attempt.task_id for attempt in task_attempts) != suite_task_ids:
        raise ValueError("runtime observation set requires a canonical execution attempt set")
    for suite_task, attempt in zip(suite_tasks, task_attempts, strict=True):
        validate_canonical_user_prompt_only_execution_attempt(attempt)
        task_preparation = (
            attempt.invocation_result.source_run_specification.source_preparation.source_preparation
        )
        decoding_result = task_preparation.source_load_result.decoding_result
        if not isinstance(decoding_result, BenchmarkSuiteJsonDecodingSuccess):
            raise ValueError("runtime observation set requires a canonical execution attempt set")
        if (
            task_preparation.selected_task is not suite_task
            or decoding_result.suite is not source_suite
        ):
            raise ValueError(
                "runtime observation set source attempts must preserve the supplied attempt set"
            )
