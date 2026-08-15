"""Read and decode one explicitly supplied canonical benchmark-suite JSON file."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from smc.application.decode_benchmark_suite_json import DeterministicBenchmarkSuiteJsonDecoder
from smc.domain.benchmark_suite_json_loading import (
    CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
    CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
    BenchmarkSuiteJsonLoadFailure,
    BenchmarkSuiteJsonLoadFailureEvidence,
    BenchmarkSuiteJsonLoadFailureReason,
    BenchmarkSuiteJsonLoadOutcome,
    BenchmarkSuiteJsonLoadResult,
    BenchmarkSuiteJsonLoadSuccess,
)


class ExplicitPathBenchmarkSuiteJsonLoader:
    """Boundedly read one absolute regular-file target and preserve its decoder result."""

    def __init__(self) -> None:
        self._decoder = DeterministicBenchmarkSuiteJsonDecoder()

    def load(self, source_path: Path) -> BenchmarkSuiteJsonLoadResult:
        if not isinstance(source_path, Path) or not source_path.is_absolute():
            raise ValueError("benchmark-suite JSON loading requires an absolute pathlib.Path")

        try:
            resolved_path = source_path.resolve(strict=True)
            before = _file_identity(resolved_path)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(source_path, BenchmarkSuiteJsonLoadFailureReason.MISSING_FILE)
        except (OSError, RuntimeError):
            return _failure(source_path, BenchmarkSuiteJsonLoadFailureReason.INACCESSIBLE_FILE)

        if not stat.S_ISREG(before[0]):
            return _failure(
                source_path,
                BenchmarkSuiteJsonLoadFailureReason.NON_REGULAR_FILE,
                observed_size_bytes=before[3],
            )
        if before[3] > CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES:
            return _failure(
                source_path,
                BenchmarkSuiteJsonLoadFailureReason.FILE_TOO_LARGE,
                observed_size_bytes=before[3],
            )

        try:
            document_bytes, opened_before, opened_after = _read_bounded_bytes(resolved_path)
        except OSError:
            return _failure(
                source_path,
                BenchmarkSuiteJsonLoadFailureReason.INACCESSIBLE_FILE,
                observed_size_bytes=before[3],
            )

        try:
            after = _file_identity(resolved_path)
            after_resolved_path = source_path.resolve(strict=True)
        except (FileNotFoundError, NotADirectoryError):
            return _failure(
                source_path,
                BenchmarkSuiteJsonLoadFailureReason.CHANGED_DURING_READ,
                observed_size_bytes=before[3],
                bytes_read=document_bytes,
            )
        except (OSError, RuntimeError):
            return _failure(
                source_path,
                BenchmarkSuiteJsonLoadFailureReason.CHANGED_DURING_READ,
                observed_size_bytes=before[3],
                bytes_read=document_bytes,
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
                BenchmarkSuiteJsonLoadFailureReason.CHANGED_DURING_READ,
                observed_size_bytes=after[3],
                bytes_read=document_bytes,
            )

        if len(document_bytes) > CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES:
            return _failure(
                source_path,
                BenchmarkSuiteJsonLoadFailureReason.FILE_TOO_LARGE,
                observed_size_bytes=len(document_bytes),
            )

        decoding_result = self._decoder.decode(document_bytes)
        return BenchmarkSuiteJsonLoadSuccess(
            loader_identity=CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
            outcome=BenchmarkSuiteJsonLoadOutcome.SUCCEEDED,
            source_path=source_path,
            maximum_size_bytes=CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
            document_bytes=document_bytes,
            decoding_result=decoding_result,
        )


type _FileIdentity = tuple[int, int, int, int, int]


def _read_bounded_bytes(path: Path) -> tuple[bytes, _FileIdentity, _FileIdentity]:
    with path.open("rb") as source:
        before = _stat_identity(os.fstat(source.fileno()))
        document_bytes = source.read(CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES + 1)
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
    reason: BenchmarkSuiteJsonLoadFailureReason,
    *,
    observed_size_bytes: int | None = None,
    bytes_read: bytes | None = None,
) -> BenchmarkSuiteJsonLoadFailure:
    return BenchmarkSuiteJsonLoadFailure(
        loader_identity=CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
        outcome=BenchmarkSuiteJsonLoadOutcome.FAILED,
        reason=reason,
        evidence=BenchmarkSuiteJsonLoadFailureEvidence(
            source_path=source_path,
            maximum_size_bytes=CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
            observed_size_bytes=observed_size_bytes,
            bytes_read=bytes_read,
        ),
    )
