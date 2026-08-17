"""Application seam for executing one canonical user-prompt-only run."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from smc.domain.user_prompt_only_run_specification import (
    UserPromptOnlyRunSpecificationSuccess,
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
