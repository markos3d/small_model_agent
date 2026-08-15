from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

import smc.adapters.filesystem.benchmark_suite_json_loader as loader_module
from smc.adapters.filesystem.benchmark_suite_json_loader import (
    ExplicitPathBenchmarkSuiteJsonLoader,
)
from smc.application.decode_benchmark_suite_json import (
    DeterministicBenchmarkSuiteJsonDecoder,
)
from smc.application.serialize_benchmark_suite_json import (
    DeterministicBenchmarkSuiteJsonSerializer,
)
from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_suite_json_decoding import (
    BenchmarkSuiteJsonDecodingFailure,
    BenchmarkSuiteJsonDecodingFailureReason,
    BenchmarkSuiteJsonDecodingSuccess,
)
from smc.domain.benchmark_suite_json_loading import (
    CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
    CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
    BenchmarkSuiteJsonLoaderIdentity,
    BenchmarkSuiteJsonLoadFailure,
    BenchmarkSuiteJsonLoadFailureEvidence,
    BenchmarkSuiteJsonLoadFailureReason,
    BenchmarkSuiteJsonLoadOutcome,
    BenchmarkSuiteJsonLoadSuccess,
)
from smc.domain.benchmark_task import (
    CANONICAL_BENCHMARK_TASK_V1,
    BenchmarkExpectedEvidence,
    BenchmarkTask,
    BenchmarkTaskCategory,
)


def _canonical_bytes() -> bytes:
    suite = BenchmarkSuite(
        format_identity=CANONICAL_BENCHMARK_SUITE_V1,
        suite_id="phase5-core",
        tasks=(
            BenchmarkTask(
                format_identity=CANONICAL_BENCHMARK_TASK_V1,
                task_id="task-a",
                category=BenchmarkTaskCategory.CROSS_STACK_FEATURE,
                prompt="Implement it.",
                repository_version="abc123",
                expected_evidence=BenchmarkExpectedEvidence(
                    required_artifact_paths=("src/task-a.ts",),
                ),
            ),
        ),
    )
    document = DeterministicBenchmarkSuiteJsonSerializer().serialize(suite)
    return document.text.encode(document.encoding)


def test_loads_exact_bytes_and_preserves_the_complete_decoder_success(tmp_path: Path) -> None:
    source_path = tmp_path / "suite.json"
    document_bytes = _canonical_bytes()
    source_path.write_bytes(document_bytes)

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(source_path)

    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    assert result.loader_identity is CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1
    assert result.outcome is BenchmarkSuiteJsonLoadOutcome.SUCCEEDED
    assert result.source_path is source_path
    assert result.maximum_size_bytes == CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES
    assert result.document_bytes == document_bytes
    assert isinstance(result.decoding_result, BenchmarkSuiteJsonDecodingSuccess)
    assert result.decoding_result.document_bytes is result.document_bytes


def test_preserves_complete_decoder_failure_and_raw_byte_evidence(tmp_path: Path) -> None:
    source_path = tmp_path / "suite.json"
    document_bytes = _canonical_bytes().removesuffix(b"\n")
    source_path.write_bytes(document_bytes)

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(source_path)

    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    assert isinstance(result.decoding_result, BenchmarkSuiteJsonDecodingFailure)
    assert (
        result.decoding_result.reason
        is BenchmarkSuiteJsonDecodingFailureReason.NONCANONICAL_DOCUMENT
    )
    assert result.decoding_result.evidence.document_bytes is result.document_bytes
    assert result.decoding_result.evidence.canonical_document_bytes == _canonical_bytes()


def test_preserves_the_decoder_result_by_identity(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = tmp_path / "suite.json"
    source_path.write_bytes(_canonical_bytes())
    decoder_result = DeterministicBenchmarkSuiteJsonDecoder().decode(_canonical_bytes())

    def return_existing_result(
        decoder: DeterministicBenchmarkSuiteJsonDecoder,
        document_bytes: bytes,
    ) -> object:
        del decoder
        assert document_bytes == _canonical_bytes()
        return decoder_result

    monkeypatch.setattr(DeterministicBenchmarkSuiteJsonDecoder, "decode", return_existing_result)

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(source_path)

    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    assert result.decoding_result is decoder_result


@pytest.mark.parametrize(
    ("name", "reason"),
    (
        ("missing.json", BenchmarkSuiteJsonLoadFailureReason.MISSING_FILE),
        ("directory", BenchmarkSuiteJsonLoadFailureReason.NON_REGULAR_FILE),
    ),
)
def test_returns_closed_missing_and_non_regular_file_evidence(
    tmp_path: Path,
    name: str,
    reason: BenchmarkSuiteJsonLoadFailureReason,
) -> None:
    (tmp_path / "directory").mkdir()

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(tmp_path / name)

    assert isinstance(result, BenchmarkSuiteJsonLoadFailure)
    assert result.reason is reason
    assert result.evidence.source_path == tmp_path / name
    assert result.evidence.bytes_read is None


def test_maps_inaccessible_read_without_host_exception_text(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = tmp_path / "suite.json"
    source_path.write_bytes(_canonical_bytes())

    def fail_read(
        path: Path,
    ) -> tuple[bytes, loader_module._FileIdentity, loader_module._FileIdentity]:
        del path
        raise PermissionError("host-specific secret")

    monkeypatch.setattr(loader_module, "_read_bounded_bytes", fail_read)

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(source_path)

    assert isinstance(result, BenchmarkSuiteJsonLoadFailure)
    assert result.reason is BenchmarkSuiteJsonLoadFailureReason.INACCESSIBLE_FILE
    assert result.evidence.observed_size_bytes == len(_canonical_bytes())
    assert "secret" not in str(result)


def test_preserves_bytes_read_when_the_file_changes_during_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = tmp_path / "suite.json"
    document_bytes = _canonical_bytes()
    source_path.write_bytes(document_bytes)
    original_read = loader_module._read_bounded_bytes

    def read_then_change(
        path: Path,
    ) -> tuple[bytes, loader_module._FileIdentity, loader_module._FileIdentity]:
        result = original_read(path)
        path.write_bytes(b"changed")
        return result

    monkeypatch.setattr(loader_module, "_read_bounded_bytes", read_then_change)

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(source_path)

    assert isinstance(result, BenchmarkSuiteJsonLoadFailure)
    assert result.reason is BenchmarkSuiteJsonLoadFailureReason.CHANGED_DURING_READ
    assert result.evidence.bytes_read == document_bytes
    assert result.evidence.observed_size_bytes == len(b"changed")


def test_rejects_oversized_file_without_reading_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = tmp_path / "suite.json"
    observed_size = CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES + 1
    source_path.write_bytes(b"x" * observed_size)

    def unexpected_read(
        path: Path,
    ) -> tuple[bytes, loader_module._FileIdentity, loader_module._FileIdentity]:
        del path
        raise AssertionError("oversized files must not be read")

    monkeypatch.setattr(loader_module, "_read_bounded_bytes", unexpected_read)

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(source_path)

    assert isinstance(result, BenchmarkSuiteJsonLoadFailure)
    assert result.reason is BenchmarkSuiteJsonLoadFailureReason.FILE_TOO_LARGE
    assert result.evidence.observed_size_bytes == observed_size
    assert result.evidence.maximum_size_bytes == CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES
    assert result.evidence.bytes_read is None


@pytest.mark.skipif(not hasattr(Path, "symlink_to"), reason="symlinks are unavailable")
def test_explicit_symlink_to_regular_file_is_supported(tmp_path: Path) -> None:
    target = tmp_path / "target.json"
    target.write_bytes(_canonical_bytes())
    source_path = tmp_path / "suite.json"
    try:
        source_path.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"symlink creation unavailable: {exc}")

    result = ExplicitPathBenchmarkSuiteJsonLoader().load(source_path)

    assert isinstance(result, BenchmarkSuiteJsonLoadSuccess)
    assert result.source_path == source_path
    assert isinstance(result.decoding_result, BenchmarkSuiteJsonDecodingSuccess)


def test_requires_an_explicit_absolute_path(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="absolute pathlib.Path"):
        ExplicitPathBenchmarkSuiteJsonLoader().load(Path("suite.json"))

    with pytest.raises(ValueError, match="absolute pathlib.Path"):
        ExplicitPathBenchmarkSuiteJsonLoader().load(str(tmp_path / "suite.json"))  # type: ignore[arg-type]


def test_load_result_is_deterministic_closed_and_immutable(tmp_path: Path) -> None:
    source_path = tmp_path / "suite.json"
    source_path.write_bytes(_canonical_bytes())
    loader = ExplicitPathBenchmarkSuiteJsonLoader()

    first = loader.load(source_path)
    second = loader.load(source_path)

    assert first == second
    assert isinstance(first, BenchmarkSuiteJsonLoadSuccess)
    with pytest.raises(ValidationError):
        first.source_path = tmp_path / "changed.json"
    with pytest.raises(ValidationError, match="supported loader identity"):
        BenchmarkSuiteJsonLoadSuccess(
            loader_identity=BenchmarkSuiteJsonLoaderIdentity(
                name="canonical_benchmark_suite_json_loader",
                version=2,
            ),
            outcome=BenchmarkSuiteJsonLoadOutcome.SUCCEEDED,
            source_path=source_path,
            maximum_size_bytes=CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
            document_bytes=_canonical_bytes(),
            decoding_result=first.decoding_result,
        )
    with pytest.raises(ValidationError, match="decoder result byte evidence"):
        BenchmarkSuiteJsonLoadSuccess(
            loader_identity=CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
            outcome=BenchmarkSuiteJsonLoadOutcome.SUCCEEDED,
            source_path=source_path,
            maximum_size_bytes=CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
            document_bytes=b"disconnected",
            decoding_result=first.decoding_result,
        )
    with pytest.raises(ValidationError, match="observed size"):
        BenchmarkSuiteJsonLoadFailure(
            loader_identity=CANONICAL_BENCHMARK_SUITE_JSON_LOADER_V1,
            outcome=BenchmarkSuiteJsonLoadOutcome.FAILED,
            reason=BenchmarkSuiteJsonLoadFailureReason.FILE_TOO_LARGE,
            evidence=BenchmarkSuiteJsonLoadFailureEvidence(
                source_path=source_path,
                maximum_size_bytes=CANONICAL_BENCHMARK_SUITE_JSON_MAX_SIZE_BYTES,
                observed_size_bytes=1,
            ),
        )
