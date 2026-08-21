"""Bounded stable-file loader for contextual completed scoring sheets."""

import os
import stat
from pathlib import Path

from smc.application.decode_contextual_human_scoring_sheet_json import (
    DeterministicContextualHumanScoringSheetJsonDecoder,
)
from smc.domain.contextual_human_scoring_loading import (
    CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
    CONTEXTUAL_HUMAN_SCORING_SHEET_MAX_SIZE_BYTES,
    ContextualHumanScoringSheetLoadFailure,
    ContextualHumanScoringSheetLoadFailureReason,
    ContextualHumanScoringSheetLoadOutcome,
    ContextualHumanScoringSheetLoadResult,
    ContextualHumanScoringSheetLoadSuccess,
)

type _FileIdentity = tuple[int, int, int, int, int]


class ExplicitPathContextualHumanScoringSheetJsonLoader:
    def __init__(self) -> None:
        self._decoder = DeterministicContextualHumanScoringSheetJsonDecoder()

    def load(self, source_path: Path) -> ContextualHumanScoringSheetLoadResult:
        if not isinstance(source_path, Path) or not source_path.is_absolute():
            raise ValueError("contextual human scoring sheet requires an absolute path")
        try:
            resolved = source_path.resolve(strict=True)
            before = _identity(resolved.stat())
        except (FileNotFoundError, NotADirectoryError):
            return _failure(source_path, ContextualHumanScoringSheetLoadFailureReason.MISSING_FILE)
        except (OSError, RuntimeError):
            return _failure(
                source_path, ContextualHumanScoringSheetLoadFailureReason.INACCESSIBLE_FILE
            )
        if not stat.S_ISREG(before[0]):
            return _failure(
                source_path,
                ContextualHumanScoringSheetLoadFailureReason.NON_REGULAR_FILE,
                before[3],
            )
        if before[3] > CONTEXTUAL_HUMAN_SCORING_SHEET_MAX_SIZE_BYTES:
            return _failure(
                source_path,
                ContextualHumanScoringSheetLoadFailureReason.FILE_TOO_LARGE,
                before[3],
            )
        try:
            with resolved.open("rb") as source:
                opened_before = _identity(os.fstat(source.fileno()))
                document_bytes = source.read(CONTEXTUAL_HUMAN_SCORING_SHEET_MAX_SIZE_BYTES + 1)
                opened_after = _identity(os.fstat(source.fileno()))
            after = _identity(resolved.stat())
            after_resolved = source_path.resolve(strict=True)
        except (FileNotFoundError, NotADirectoryError, OSError, RuntimeError):
            return _failure(
                source_path,
                ContextualHumanScoringSheetLoadFailureReason.CHANGED_DURING_READ,
                before[3],
            )
        if (
            before != opened_before
            or opened_before != opened_after
            or opened_after != after
            or len(document_bytes) != after[3]
            or after_resolved != resolved
        ):
            return _failure(
                source_path,
                ContextualHumanScoringSheetLoadFailureReason.CHANGED_DURING_READ,
                after[3],
            )
        if len(document_bytes) > CONTEXTUAL_HUMAN_SCORING_SHEET_MAX_SIZE_BYTES:
            return _failure(
                source_path,
                ContextualHumanScoringSheetLoadFailureReason.FILE_TOO_LARGE,
                len(document_bytes),
            )
        return ContextualHumanScoringSheetLoadSuccess(
            loader_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
            outcome=ContextualHumanScoringSheetLoadOutcome.SUCCEEDED,
            source_path=source_path,
            maximum_size_bytes=CONTEXTUAL_HUMAN_SCORING_SHEET_MAX_SIZE_BYTES,
            decoding_result=self._decoder.decode(document_bytes),
        )


def _identity(value: os.stat_result) -> _FileIdentity:
    return value.st_mode, value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns


def _failure(
    path: Path,
    reason: ContextualHumanScoringSheetLoadFailureReason,
    observed: int | None = None,
) -> ContextualHumanScoringSheetLoadFailure:
    return ContextualHumanScoringSheetLoadFailure(
        loader_identity=CANONICAL_CONTEXTUAL_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
        outcome=ContextualHumanScoringSheetLoadOutcome.FAILED,
        reason=reason,
        source_path=path,
        maximum_size_bytes=CONTEXTUAL_HUMAN_SCORING_SHEET_MAX_SIZE_BYTES,
        observed_size_bytes=observed,
    )
