"""Prepare one pinned root-AGENTS.md baseline input without model execution."""

from __future__ import annotations

import re

from smc.application.ports.agents_md_source import (
    AgentsMdSourceContent,
    AgentsMdSourcePort,
)
from smc.application.prepare_benchmark_task import BenchmarkTaskPreparationResult
from smc.domain.agents_md_baseline_input_preparation import (
    CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1,
    CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
    CANONICAL_AGENTS_MD_PATH,
    GIT_COMMIT_PATTERN,
    AgentsMdBaselineInputPreparationFailure,
    AgentsMdBaselineInputPreparationFailureReason,
    AgentsMdBaselineInputPreparationOutcome,
    AgentsMdBaselineInputPreparationSuccess,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_task_preparation import (
    BenchmarkTaskPreparationFailure,
    BenchmarkTaskPreparationSuccess,
)

type AgentsMdBaselineInputPreparationResult = (
    AgentsMdBaselineInputPreparationSuccess
    | AgentsMdBaselineInputPreparationFailure
    | BenchmarkTaskPreparationFailure
    | BenchmarkSuiteJsonDecodingFailure
)


class DeterministicAgentsMdBaselineInputPreparer:
    def __init__(self, source: AgentsMdSourcePort) -> None:
        self._source = source

    def prepare(
        self,
        preparation: BenchmarkTaskPreparationResult,
        repository_revision: str,
    ) -> AgentsMdBaselineInputPreparationResult:
        if not isinstance(preparation, BenchmarkTaskPreparationSuccess):
            return preparation
        if preparation.baseline_identity is not BenchmarkBaselineIdentity.AGENTS_MD:
            return _failure(
                preparation,
                AgentsMdBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY,
            )
        if (
            not isinstance(repository_revision, str)
            or re.fullmatch(GIT_COMMIT_PATTERN, repository_revision) is None
        ):
            return _failure(
                preparation,
                AgentsMdBaselineInputPreparationFailureReason.INVALID_REPOSITORY_REVISION,
            )
        if repository_revision != preparation.selected_task.repository_version:
            return _failure(
                preparation,
                AgentsMdBaselineInputPreparationFailureReason.REPOSITORY_REVISION_MISMATCH,
            )

        source_result = self._source.read()
        if not isinstance(source_result, AgentsMdSourceContent):
            if (
                source_result.logical_path != CANONICAL_AGENTS_MD_PATH
                or source_result.maximum_size_bytes != CANONICAL_AGENTS_MD_MAX_SIZE_BYTES
            ):
                return _failure(
                    preparation,
                    AgentsMdBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE,
                )
            return _failure(
                preparation,
                source_result.reason,
                observed_size_bytes=source_result.observed_size_bytes,
            )
        if (
            source_result.logical_path != CANONICAL_AGENTS_MD_PATH
            or source_result.maximum_size_bytes != CANONICAL_AGENTS_MD_MAX_SIZE_BYTES
            or len(source_result.document_bytes) > CANONICAL_AGENTS_MD_MAX_SIZE_BYTES
        ):
            return _failure(
                preparation,
                AgentsMdBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE,
            )
        try:
            decoded = source_result.document_bytes.decode("utf-8")
        except UnicodeDecodeError:
            return _failure(
                preparation,
                AgentsMdBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE,
            )
        if decoded != source_result.text:
            return _failure(
                preparation,
                AgentsMdBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE,
            )
        if not source_result.text.strip():
            return _failure(
                preparation,
                AgentsMdBaselineInputPreparationFailureReason.EMPTY_INPUT,
                observed_size_bytes=len(source_result.document_bytes),
            )
        return AgentsMdBaselineInputPreparationSuccess(
            format_identity=CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1,
            outcome=AgentsMdBaselineInputPreparationOutcome.SUCCEEDED,
            source_preparation=preparation,
            repository_revision=repository_revision,
            logical_path=source_result.logical_path,
            maximum_size_bytes=source_result.maximum_size_bytes,
            document_bytes=source_result.document_bytes,
            baseline_input=source_result.text,
        )


def _failure(
    preparation: BenchmarkTaskPreparationSuccess,
    reason: AgentsMdBaselineInputPreparationFailureReason,
    *,
    observed_size_bytes: int | None = None,
) -> AgentsMdBaselineInputPreparationFailure:
    return AgentsMdBaselineInputPreparationFailure(
        format_identity=CANONICAL_AGENTS_MD_BASELINE_INPUT_PREPARATION_V1,
        outcome=AgentsMdBaselineInputPreparationOutcome.FAILED,
        reason=reason,
        source_preparation=preparation,
        logical_path=CANONICAL_AGENTS_MD_PATH,
        maximum_size_bytes=CANONICAL_AGENTS_MD_MAX_SIZE_BYTES,
        observed_size_bytes=observed_size_bytes,
    )
