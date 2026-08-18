"""Read and decode one explicitly supplied completed human scoring sheet."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from smc.application.decode_user_prompt_only_human_scoring_sheet_json import (
    DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_loading import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess,
)


class ExplicitPathCompletedHumanScoringSheetJsonLoader:
    """Boundedly read one stable regular-file target and delegate exact decoding."""

    def __init__(self) -> None:
        self._decoder = DeterministicUserPromptOnlyHumanScoringSheetJsonDecoder()

    def load(self, source_path: Path) -> UserPromptOnlyCompletedHumanScoringSheetJsonLoadResult:
        if not isinstance(source_path, Path) or not source_path.is_absolute():
            raise ValueError(
                "completed human scoring sheet loading requires an absolute pathlib.Path"
            )

        try:
            resolved_path = source_path.resolve(strict=True)
            before = _file_identity(resolved_path)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(
                source_path,
                UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.MISSING_FILE,
            )
        except (OSError, RuntimeError):
            return _failure(
                source_path,
                UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.INACCESSIBLE_FILE,
            )

        if not stat.S_ISREG(before[0]):
            return _failure(
                source_path,
                UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.NON_REGULAR_FILE,
                observed_size_bytes=before[3],
            )
        if before[3] > CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES:
            return _failure(
                source_path,
                UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.FILE_TOO_LARGE,
                observed_size_bytes=before[3],
            )

        try:
            document_bytes, opened_before, opened_after = _read_bounded_bytes(resolved_path)
        except OSError:
            return _failure(
                source_path,
                UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.INACCESSIBLE_FILE,
                observed_size_bytes=before[3],
            )

        try:
            after = _file_identity(resolved_path)
            after_resolved_path = source_path.resolve(strict=True)
        except (FileNotFoundError, NotADirectoryError, OSError, RuntimeError):
            return _failure(
                source_path,
                UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.CHANGED_DURING_READ,
                observed_size_bytes=before[3],
            )

        if (
            before != opened_before
            or opened_before != opened_after
            or opened_after != after
            or len(document_bytes) != after[3]
            or after_resolved_path != resolved_path
        ):
            return _failure(
                source_path,
                UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.CHANGED_DURING_READ,
                observed_size_bytes=after[3],
            )
        if len(document_bytes) > (
            CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES
        ):
            return _failure(
                source_path,
                UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.FILE_TOO_LARGE,
                observed_size_bytes=len(document_bytes),
            )

        return UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess(
            loader_identity=(
                CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1
            ),
            outcome=UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome.SUCCEEDED,
            source_path=source_path,
            maximum_size_bytes=(
                CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES
            ),
            decoding_result=self._decoder.decode(document_bytes),
        )


type _FileIdentity = tuple[int, int, int, int, int]


def _read_bounded_bytes(path: Path) -> tuple[bytes, _FileIdentity, _FileIdentity]:
    with path.open("rb") as source:
        before = _stat_identity(os.fstat(source.fileno()))
        document_bytes = source.read(
            CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES + 1
        )
        after = _stat_identity(os.fstat(source.fileno()))
    return document_bytes, before, after


def _file_identity(path: Path) -> _FileIdentity:
    return _stat_identity(path.stat())


def _stat_identity(file_stat: os.stat_result) -> _FileIdentity:
    return (
        file_stat.st_mode,
        file_stat.st_dev,
        file_stat.st_ino,
        file_stat.st_size,
        file_stat.st_mtime_ns,
    )


def _failure(
    source_path: Path,
    reason: UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason,
    *,
    observed_size_bytes: int | None = None,
) -> UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure:
    return UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure(
        loader_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome.FAILED,
        reason=reason,
        source_path=source_path,
        maximum_size_bytes=(
            CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES
        ),
        observed_size_bytes=observed_size_bytes,
    )
