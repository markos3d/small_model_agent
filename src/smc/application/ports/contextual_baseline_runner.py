"""Application seam for executing one canonical contextual baseline run."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)
from smc.domain.user_prompt_only_runtime_observation import (
    AvailableElapsedTimeEvidence,
    AvailableTerminationEvidence,
    AvailableTokenCountEvidence,
    OpenAiCompatibleRuntimeEvidence,
    UnavailableElapsedTimeEvidence,
    UnavailableTerminationEvidence,
    UnavailableTokenCountEvidence,
)


@dataclass(frozen=True)
class ContextualBaselineRunnerResponse:
    source_run_specification: ContextualBaselineRunSpecificationSuccess
    output_text: str | None


class ContextualBaselineRunnerPort(Protocol):
    def invoke(
        self,
        run_specification: ContextualBaselineRunSpecificationSuccess,
    ) -> ContextualBaselineRunnerResponse: ...


class ContextualBaselineInvocationEvidence(Protocol):
    @property
    def runtime_evidence(self) -> OpenAiCompatibleRuntimeEvidence: ...

    @property
    def elapsed_time_evidence(
        self,
    ) -> AvailableElapsedTimeEvidence | UnavailableElapsedTimeEvidence: ...

    @property
    def token_count_evidence(
        self,
    ) -> AvailableTokenCountEvidence | UnavailableTokenCountEvidence: ...

    @property
    def termination_evidence(
        self,
    ) -> AvailableTerminationEvidence | UnavailableTerminationEvidence: ...


class ContextualBaselineEvidenceTakingRunnerPort(ContextualBaselineRunnerPort, Protocol):
    def take_invocation_evidence(self) -> ContextualBaselineInvocationEvidence: ...
