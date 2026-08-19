"""Closed Phase 5 contract for one root-AGENTS.md baseline input."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess

CANONICAL_AGENTS_MD_PATH = "AGENTS.md"
CANONICAL_AGENTS_MD_MAX_SIZE_BYTES = 1_048_576
GIT_COMMIT_PATTERN = r"^[0-9a-f]{40}$"


class AgentsMdBaselineInputPreparationFormatIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1 = AgentsMdBaselineInputPreparationFormatIdentity(
    name="canonical_agents_md_baseline_input_preparation",
    version=1,
)


class AgentsMdBaselineInputPreparationOutcome(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AgentsMdBaselineInputPreparationFailureReason(StrEnum):
    UNSUPPORTED_BASELINE_IDENTITY = "unsupported_baseline_identity"
    INVALID_REPOSITORY_REVISION = "invalid_repository_revision"
    REPOSITORY_REVISION_MISMATCH = "repository_revision_mismatch"
    MISSING_INPUT = "missing_input"
    NON_REGULAR_INPUT = "non_regular_input"
    INACCESSIBLE_INPUT = "inaccessible_input"
    INPUT_TOO_LARGE = "input_too_large"
    CHANGED_DURING_READ = "changed_during_read"
    INVALID_UTF8 = "invalid_utf8"
    EMPTY_INPUT = "empty_input"
    INCONSISTENT_SOURCE_EVIDENCE = "inconsistent_source_evidence"


class AgentsMdBaselineInputPreparationSuccess(BaseModel):
    """Exact root instruction bytes and text bound to one prepared task."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: AgentsMdBaselineInputPreparationFormatIdentity
    outcome: AgentsMdBaselineInputPreparationOutcome
    source_preparation: InstanceOf[BenchmarkTaskPreparationSuccess]
    repository_revision: str = Field(pattern=GIT_COMMIT_PATTERN, strict=True)
    logical_path: str = Field(strict=True)
    maximum_size_bytes: int = Field(gt=0, strict=True)
    document_bytes: bytes
    baseline_input: str = Field(min_length=1, strict=True)

    @model_validator(mode="after")
    def validate_success(self) -> AgentsMdBaselineInputPreparationSuccess:
        _validate_common(self.format_identity, self.outcome, expected_success=True)
        if self.source_preparation.baseline_identity is not BenchmarkBaselineIdentity.AGENTS_MD:
            raise ValueError("AGENTS.md input requires the agents_md baseline")
        if self.repository_revision != self.source_preparation.selected_task.repository_version:
            raise ValueError("AGENTS.md input requires the prepared repository revision")
        if self.logical_path != CANONICAL_AGENTS_MD_PATH:
            raise ValueError("AGENTS.md input requires the canonical root path")
        if self.maximum_size_bytes != CANONICAL_AGENTS_MD_MAX_SIZE_BYTES:
            raise ValueError("AGENTS.md input requires the canonical size bound")
        if len(self.document_bytes) > self.maximum_size_bytes:
            raise ValueError("AGENTS.md input bytes exceed the canonical size bound")
        try:
            decoded = self.document_bytes.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError("AGENTS.md input bytes must be valid UTF-8") from error
        if decoded != self.baseline_input:
            raise ValueError("AGENTS.md text must exactly decode the source bytes")
        if not self.baseline_input.strip():
            raise ValueError("AGENTS.md input must contain non-whitespace instructions")
        return self


class AgentsMdBaselineInputPreparationFailure(BaseModel):
    """Sanitized closed evidence for an unavailable AGENTS.md baseline input."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: AgentsMdBaselineInputPreparationFormatIdentity
    outcome: AgentsMdBaselineInputPreparationOutcome
    reason: AgentsMdBaselineInputPreparationFailureReason
    source_preparation: InstanceOf[BenchmarkTaskPreparationSuccess]
    logical_path: str = Field(strict=True)
    maximum_size_bytes: int = Field(gt=0, strict=True)
    observed_size_bytes: int | None = Field(default=None, ge=0, strict=True)

    @model_validator(mode="after")
    def validate_failure(self) -> AgentsMdBaselineInputPreparationFailure:
        _validate_common(self.format_identity, self.outcome, expected_success=False)
        if self.logical_path != CANONICAL_AGENTS_MD_PATH:
            raise ValueError("AGENTS.md failure requires the canonical root path")
        if self.maximum_size_bytes != CANONICAL_AGENTS_MD_MAX_SIZE_BYTES:
            raise ValueError("AGENTS.md failure requires the canonical size bound")
        return self


def _validate_common(
    identity: AgentsMdBaselineInputPreparationFormatIdentity,
    outcome: AgentsMdBaselineInputPreparationOutcome,
    *,
    expected_success: bool,
) -> None:
    if identity != CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1:
        raise ValueError("AGENTS.md preparation requires the supported identity")
    expected = (
        AgentsMdBaselineInputPreparationOutcome.SUCCEEDED
        if expected_success
        else AgentsMdBaselineInputPreparationOutcome.FAILED
    )
    if outcome is not expected:
        raise ValueError(f"AGENTS.md preparation requires the {expected.value} outcome")
