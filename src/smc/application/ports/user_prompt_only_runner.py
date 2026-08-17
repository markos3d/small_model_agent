"""Application seam for executing one canonical user-prompt-only run."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.user_prompt_only_run_specification import (
    UserPromptOnlyRunSpecificationSuccess,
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
class UserPromptOnlyRunnerResponse:
    """Runner-returned source evidence and exact raw generated text."""

    source_run_specification: UserPromptOnlyRunSpecificationSuccess
    output_text: str | None


class UserPromptOnlyRunnerPort(Protocol):
    def invoke(
        self,
        run_specification: UserPromptOnlyRunSpecificationSuccess,
    ) -> UserPromptOnlyRunnerResponse: ...


class UserPromptOnlyInvocationEvidence(Protocol):
    """The four runtime-observation evidence unions of one runner invocation."""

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


class UserPromptOnlyEvidenceTakingRunnerPort(UserPromptOnlyRunnerPort, Protocol):
    """The runner port joined with taking the single-invocation evidence once."""

    def take_invocation_evidence(self) -> UserPromptOnlyInvocationEvidence: ...
