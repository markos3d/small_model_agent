"""Task-keyed runtime observations for one contextual attempt set."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.contextual_baseline_execution_attempt_set import (
    CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1,
    ContextualBaselineExecutionAttemptSet,
    validate_canonical_contextual_baseline_execution_attempt,
)
from smc.domain.contextual_baseline_runtime_observation import (
    ContextualBaselineRuntimeObservation,
    validate_canonical_contextual_baseline_runtime_observation,
)


class ContextualBaselineRuntimeObservationSetFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1 = (
    ContextualBaselineRuntimeObservationSetFormatIdentity(
        name="canonical_contextual_baseline_runtime_observation_set", version=1
    )
)


class ContextualBaselineRuntimeObservationSet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    format_identity: ContextualBaselineRuntimeObservationSetFormatIdentity
    source_attempt_set: InstanceOf[ContextualBaselineExecutionAttemptSet]
    observations: tuple[InstanceOf[ContextualBaselineRuntimeObservation], ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_set(self) -> ContextualBaselineRuntimeObservationSet:
        if self.format_identity != CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_SET_V1:
            raise ValueError("contextual observation set requires the supported identity")
        if (
            self.source_attempt_set.format_identity
            != CANONICAL_CONTEXTUAL_BASELINE_EXECUTION_ATTEMPT_SET_V1
        ):
            raise ValueError("contextual observation set requires a canonical attempt set")
        attempt_ids = tuple(item.task_id for item in self.source_attempt_set.task_attempts)
        observation_ids = tuple(item.source_attempt.task_id for item in self.observations)
        if len(set(observation_ids)) != len(observation_ids):
            raise ValueError("contextual observation task IDs must be unique")
        if set(observation_ids).difference(attempt_ids):
            raise ValueError("contextual observation set contains unknown task IDs")
        if set(attempt_ids).difference(observation_ids):
            raise ValueError("contextual observation set is missing attempt task IDs")
        by_id = {item.source_attempt.task_id: item for item in self.observations}
        canonical = tuple(by_id[task_id] for task_id in attempt_ids)
        for attempt, observation in zip(
            self.source_attempt_set.task_attempts, canonical, strict=True
        ):
            validate_canonical_contextual_baseline_execution_attempt(attempt)
            validate_canonical_contextual_baseline_runtime_observation(observation)
            if observation.source_attempt is not attempt:
                raise ValueError("contextual observation must preserve its supplied attempt")
        object.__setattr__(self, "observations", canonical)
        return self
