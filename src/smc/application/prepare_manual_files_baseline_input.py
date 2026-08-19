"""Prepare one canonical manually-selected-files baseline input."""

from __future__ import annotations

import re

from smc.application.ports.manual_selected_file_source import (
    ManualSelectedFileSourceContent,
    ManualSelectedFileSourcePort,
)
from smc.application.prepare_benchmark_task import BenchmarkTaskPreparationResult
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingFailure
from smc.domain.benchmark_task_preparation import (
    BenchmarkTaskPreparationFailure,
    BenchmarkTaskPreparationSuccess,
)
from smc.domain.manual_file_selection import (
    CANONICAL_MANUAL_FILES_BASELINE_INPUT_PREPARATION_V1,
    MANUAL_SELECTED_FILE_MAX_SIZE_BYTES,
    MANUAL_SELECTED_FILES_MAX_TOTAL_SIZE_BYTES,
    ManualFilesBaselineInputPreparationFailure,
    ManualFilesBaselineInputPreparationFailureReason,
    ManualFilesBaselineInputPreparationOutcome,
    ManualFilesBaselineInputPreparationSuccess,
    ManualFileSelectionManifestDecodingFailure,
    ManualFileSelectionManifestDecodingSuccess,
    ManualFileSelectionManifestLoadFailure,
    ManualFileSelectionManifestLoadResult,
    ManualSelectedFile,
    canonical_manual_files_context_json_text,
    validate_manifest_against_suite,
)

type ManualFilesBaselineInputPreparationResult = (
    ManualFilesBaselineInputPreparationSuccess
    | ManualFilesBaselineInputPreparationFailure
    | ManualFileSelectionManifestLoadFailure
    | ManualFileSelectionManifestDecodingFailure
    | BenchmarkTaskPreparationFailure
    | BenchmarkSuiteJsonDecodingFailure
)


class DeterministicManualFilesBaselineInputPreparer:
    def __init__(self, source: ManualSelectedFileSourcePort) -> None:
        self._source = source

    def prepare(
        self,
        preparation: BenchmarkTaskPreparationResult,
        manifest_load: ManualFileSelectionManifestLoadResult,
        repository_revision: str,
    ) -> ManualFilesBaselineInputPreparationResult:
        if not isinstance(preparation, BenchmarkTaskPreparationSuccess):
            return preparation
        if preparation.baseline_identity is not BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES:
            return _failure(
                preparation,
                ManualFilesBaselineInputPreparationFailureReason.UNSUPPORTED_BASELINE_IDENTITY,
            )
        if isinstance(manifest_load, ManualFileSelectionManifestLoadFailure):
            return manifest_load
        decoding = manifest_load.decoding_result
        if isinstance(decoding, ManualFileSelectionManifestDecodingFailure):
            return decoding
        assert isinstance(decoding, ManualFileSelectionManifestDecodingSuccess)

        suite_failure = validate_manifest_against_suite(
            decoding.manifest, preparation.source_load_result
        )
        if suite_failure is not None:
            return _failure(preparation, suite_failure)
        if (
            not isinstance(repository_revision, str)
            or re.fullmatch(r"[0-9a-f]{40}", repository_revision) is None
        ):
            return _failure(
                preparation,
                ManualFilesBaselineInputPreparationFailureReason.INVALID_REPOSITORY_REVISION,
            )
        selected_entry = next(
            entry
            for entry in decoding.manifest.tasks
            if entry.task_id == preparation.selected_task.task_id
        )
        if selected_entry.repository_version != repository_revision:
            return _failure(
                preparation,
                ManualFilesBaselineInputPreparationFailureReason.REPOSITORY_REVISION_MISMATCH,
            )

        selected_files: list[ManualSelectedFile] = []
        total = 0
        for relative_path in selected_entry.selected_file_paths:
            source_result = self._source.read(relative_path)
            if not isinstance(source_result, ManualSelectedFileSourceContent):
                allowed_source_reasons = {
                    ManualFilesBaselineInputPreparationFailureReason.MISSING_INPUT,
                    ManualFilesBaselineInputPreparationFailureReason.NON_REGULAR_INPUT,
                    ManualFilesBaselineInputPreparationFailureReason.SYMLINK_INPUT,
                    ManualFilesBaselineInputPreparationFailureReason.REPOSITORY_ESCAPE,
                    ManualFilesBaselineInputPreparationFailureReason.INACCESSIBLE_INPUT,
                    ManualFilesBaselineInputPreparationFailureReason.INPUT_TOO_LARGE,
                    ManualFilesBaselineInputPreparationFailureReason.CHANGED_DURING_READ,
                    ManualFilesBaselineInputPreparationFailureReason.INVALID_UTF8,
                }
                if (
                    source_result.relative_path != relative_path
                    or source_result.reason not in allowed_source_reasons
                ):
                    return _failure(
                        preparation,
                        ManualFilesBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE,
                        failed_relative_path=relative_path,
                    )
                return _failure(
                    preparation,
                    source_result.reason,
                    failed_relative_path=relative_path,
                    observed_size_bytes=source_result.observed_size_bytes,
                )
            if (
                source_result.relative_path != relative_path
                or source_result.maximum_size_bytes != MANUAL_SELECTED_FILE_MAX_SIZE_BYTES
                or len(source_result.document_bytes) > MANUAL_SELECTED_FILE_MAX_SIZE_BYTES
            ):
                return _failure(
                    preparation,
                    ManualFilesBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE,
                    failed_relative_path=relative_path,
                )
            try:
                decoded_text = source_result.document_bytes.decode("utf-8")
            except UnicodeDecodeError:
                return _failure(
                    preparation,
                    ManualFilesBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE,
                    failed_relative_path=relative_path,
                )
            if decoded_text != source_result.text:
                return _failure(
                    preparation,
                    ManualFilesBaselineInputPreparationFailureReason.INCONSISTENT_SOURCE_EVIDENCE,
                    failed_relative_path=relative_path,
                )
            total += len(source_result.document_bytes)
            if total > MANUAL_SELECTED_FILES_MAX_TOTAL_SIZE_BYTES:
                return _failure(
                    preparation,
                    ManualFilesBaselineInputPreparationFailureReason.TOTAL_INPUT_TOO_LARGE,
                    failed_relative_path=relative_path,
                    observed_size_bytes=total,
                )
            selected_files.append(
                ManualSelectedFile(
                    relative_path=relative_path,
                    maximum_size_bytes=source_result.maximum_size_bytes,
                    document_bytes=source_result.document_bytes,
                    text=source_result.text,
                )
            )
        files = tuple(selected_files)
        return ManualFilesBaselineInputPreparationSuccess(
            format_identity=CANONICAL_MANUAL_FILES_BASELINE_INPUT_PREPARATION_V1,
            outcome=ManualFilesBaselineInputPreparationOutcome.SUCCEEDED,
            source_preparation=preparation,
            source_manifest_load=manifest_load,
            selected_entry=selected_entry,
            repository_revision=repository_revision,
            selected_files=files,
            total_size_bytes=total,
            maximum_total_size_bytes=MANUAL_SELECTED_FILES_MAX_TOTAL_SIZE_BYTES,
            baseline_input=canonical_manual_files_context_json_text(files),
        )


def _failure(
    preparation: BenchmarkTaskPreparationSuccess,
    reason: ManualFilesBaselineInputPreparationFailureReason,
    *,
    failed_relative_path: str | None = None,
    observed_size_bytes: int | None = None,
) -> ManualFilesBaselineInputPreparationFailure:
    return ManualFilesBaselineInputPreparationFailure(
        format_identity=CANONICAL_MANUAL_FILES_BASELINE_INPUT_PREPARATION_V1,
        outcome=ManualFilesBaselineInputPreparationOutcome.FAILED,
        reason=reason,
        source_preparation=preparation,
        failed_relative_path=failed_relative_path,
        observed_size_bytes=observed_size_bytes,
    )
