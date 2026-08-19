"""Stable bounded loader for one explicit SMC context baseline plan."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from smc.application.decode_smc_context_baseline_plan import (
    DeterministicSmcContextBaselinePlanDecoder,
)
from smc.domain.smc_context_baseline_plan import (
    CANONICAL_SMC_CONTEXT_BASELINE_PLAN_LOADER_V1,
    SMC_CONTEXT_BASELINE_PLAN_MAX_SIZE_BYTES,
    SmcContextBaselinePlanLoadFailure,
    SmcContextBaselinePlanLoadFailureReason,
    SmcContextBaselinePlanLoadResult,
    SmcContextBaselinePlanLoadSuccess,
)

type _FileIdentity = tuple[int, int, int, int, int]


class ExplicitPathSmcContextBaselinePlanLoader:
    def __init__(self) -> None:
        self._decoder = DeterministicSmcContextBaselinePlanDecoder()

    def load(self, source_path: Path) -> SmcContextBaselinePlanLoadResult:
        if not isinstance(source_path, Path) or not source_path.is_absolute():
            raise ValueError("SMC context plan loading requires an absolute pathlib.Path")
        try:
            resolved = source_path.resolve(strict=True)
            before = _identity(resolved)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(source_path, SmcContextBaselinePlanLoadFailureReason.MISSING_FILE)
        except (OSError, RuntimeError):
            return _failure(source_path, SmcContextBaselinePlanLoadFailureReason.INACCESSIBLE_FILE)
        if not stat.S_ISREG(before[0]):
            return _failure(
                source_path, SmcContextBaselinePlanLoadFailureReason.NON_REGULAR_FILE, before[3]
            )
        if before[3] > SMC_CONTEXT_BASELINE_PLAN_MAX_SIZE_BYTES:
            return _failure(
                source_path, SmcContextBaselinePlanLoadFailureReason.FILE_TOO_LARGE, before[3]
            )
        try:
            with resolved.open("rb") as source:
                opened_before = _stat_identity(os.fstat(source.fileno()))
                document_bytes = source.read(SMC_CONTEXT_BASELINE_PLAN_MAX_SIZE_BYTES + 1)
                opened_after = _stat_identity(os.fstat(source.fileno()))
            after = _identity(resolved)
            resolved_after = source_path.resolve(strict=True)
        except (FileNotFoundError, NotADirectoryError, OSError, RuntimeError):
            return _failure(
                source_path, SmcContextBaselinePlanLoadFailureReason.CHANGED_DURING_READ
            )
        if (
            before != opened_before
            or opened_before != opened_after
            or opened_after != after
            or resolved_after != resolved
            or len(document_bytes) != after[3]
        ):
            return _failure(
                source_path,
                SmcContextBaselinePlanLoadFailureReason.CHANGED_DURING_READ,
                after[3],
            )
        return SmcContextBaselinePlanLoadSuccess(
            loader_identity=CANONICAL_SMC_CONTEXT_BASELINE_PLAN_LOADER_V1,
            source_path=source_path,
            maximum_size_bytes=SMC_CONTEXT_BASELINE_PLAN_MAX_SIZE_BYTES,
            document_bytes=document_bytes,
            decoding_result=self._decoder.decode(document_bytes),
        )


def _identity(path: Path) -> _FileIdentity:
    return _stat_identity(path.stat())


def _stat_identity(value: os.stat_result) -> _FileIdentity:
    return (value.st_mode, value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns)


def _failure(
    path: Path,
    reason: SmcContextBaselinePlanLoadFailureReason,
    size: int | None = None,
) -> SmcContextBaselinePlanLoadFailure:
    return SmcContextBaselinePlanLoadFailure(
        loader_identity=CANONICAL_SMC_CONTEXT_BASELINE_PLAN_LOADER_V1,
        reason=reason,
        source_path=path,
        maximum_size_bytes=SMC_CONTEXT_BASELINE_PLAN_MAX_SIZE_BYTES,
        observed_size_bytes=size,
    )
