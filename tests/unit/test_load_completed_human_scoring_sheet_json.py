from __future__ import annotations

from pathlib import Path

import pytest

import smc.adapters.filesystem.completed_human_scoring_sheet_json_loader as loader_module
from smc.adapters.filesystem.completed_human_scoring_sheet_json_loader import (
    ExplicitPathCompletedHumanScoringSheetJsonLoader,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_loading import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1,
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome,
    UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess,
)
from smc.domain.user_prompt_only_human_scoring_sheet_ingestion import (
    UserPromptOnlyHumanScoringSheetJsonDecodingFailure,
    UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason,
    UserPromptOnlyHumanScoringSheetJsonDecodingSuccess,
)
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def _canonical_bytes() -> bytes:
    return _completed_sheet(_trace_set()).document_bytes


def test_loads_exact_completed_sheet_and_preserves_decoder_success(tmp_path: Path) -> None:
    source_path = tmp_path / "completed.json"
    document_bytes = _canonical_bytes()
    source_path.write_bytes(document_bytes)

    result = ExplicitPathCompletedHumanScoringSheetJsonLoader().load(source_path)

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess)
    assert result.loader_identity is (
        CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_LOADER_V1
    )
    assert result.outcome is UserPromptOnlyCompletedHumanScoringSheetJsonLoadOutcome.SUCCEEDED
    assert result.source_path is source_path
    assert result.maximum_size_bytes == (
        CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES
    )
    assert isinstance(result.decoding_result, UserPromptOnlyHumanScoringSheetJsonDecodingSuccess)
    assert result.decoding_result.document_bytes == document_bytes


def test_stable_noncanonical_read_preserves_sanitized_decoder_failure(tmp_path: Path) -> None:
    source_path = tmp_path / "completed.json"
    source_path.write_bytes(_canonical_bytes().removesuffix(b"\n"))

    result = ExplicitPathCompletedHumanScoringSheetJsonLoader().load(source_path)

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess)
    assert isinstance(result.decoding_result, UserPromptOnlyHumanScoringSheetJsonDecodingFailure)
    assert (
        result.decoding_result.reason
        is UserPromptOnlyHumanScoringSheetJsonDecodingFailureReason.NONCANONICAL_DOCUMENT
    )
    assert set(result.decoding_result.model_dump()) == {"decoder_identity", "outcome", "reason"}


@pytest.mark.parametrize(
    ("name", "reason"),
    (
        (
            "missing.json",
            UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.MISSING_FILE,
        ),
        (
            "directory",
            UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.NON_REGULAR_FILE,
        ),
    ),
)
def test_returns_closed_missing_and_non_regular_failures(
    tmp_path: Path,
    name: str,
    reason: UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason,
) -> None:
    (tmp_path / "directory").mkdir()

    result = ExplicitPathCompletedHumanScoringSheetJsonLoader().load(tmp_path / name)

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure)
    assert result.reason is reason
    assert result.source_path == tmp_path / name
    assert set(result.model_dump()) == {
        "loader_identity",
        "outcome",
        "reason",
        "source_path",
        "maximum_size_bytes",
        "observed_size_bytes",
    }


def test_maps_inaccessible_and_changed_reads_without_bytes_or_host_details(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source_path = tmp_path / "completed.json"
    document_bytes = _canonical_bytes()
    source_path.write_bytes(document_bytes)

    def fail_read(
        path: Path,
    ) -> tuple[bytes, loader_module._FileIdentity, loader_module._FileIdentity]:
        del path
        raise PermissionError("host-specific secret")

    monkeypatch.setattr(loader_module, "_read_bounded_bytes", fail_read)
    inaccessible = ExplicitPathCompletedHumanScoringSheetJsonLoader().load(source_path)
    assert isinstance(inaccessible, UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure)
    assert (
        inaccessible.reason
        is UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.INACCESSIBLE_FILE
    )
    assert "secret" not in str(inaccessible)
    assert document_bytes.hex() not in str(inaccessible)

    monkeypatch.undo()
    original_read = loader_module._read_bounded_bytes

    def read_then_change(
        path: Path,
    ) -> tuple[bytes, loader_module._FileIdentity, loader_module._FileIdentity]:
        result = original_read(path)
        path.write_bytes(b"changed")
        return result

    monkeypatch.setattr(loader_module, "_read_bounded_bytes", read_then_change)
    changed = ExplicitPathCompletedHumanScoringSheetJsonLoader().load(source_path)
    assert isinstance(changed, UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure)
    assert (
        changed.reason
        is UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.CHANGED_DURING_READ
    )
    assert "document_bytes" not in str(changed)


def test_rejects_oversized_file_before_reading(tmp_path: Path) -> None:
    source_path = tmp_path / "completed.json"
    with source_path.open("wb") as source:
        source.truncate(
            CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES + 1
        )

    result = ExplicitPathCompletedHumanScoringSheetJsonLoader().load(source_path)

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailure)
    assert (
        result.reason
        is UserPromptOnlyCompletedHumanScoringSheetJsonLoadFailureReason.FILE_TOO_LARGE
    )
    assert result.observed_size_bytes == (
        CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_JSON_MAX_SIZE_BYTES + 1
    )


@pytest.mark.skipif(not hasattr(Path, "symlink_to"), reason="symlinks are unavailable")
def test_explicit_symlink_to_regular_file_is_supported(tmp_path: Path) -> None:
    target = tmp_path / "target.json"
    target.write_bytes(_canonical_bytes())
    source_path = tmp_path / "completed.json"
    try:
        source_path.symlink_to(target)
    except OSError as exc:
        pytest.skip(f"symlink creation unavailable: {exc}")

    result = ExplicitPathCompletedHumanScoringSheetJsonLoader().load(source_path)

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetJsonLoadSuccess)
    assert result.source_path is source_path


def test_requires_explicit_absolute_path(tmp_path: Path) -> None:
    loader = ExplicitPathCompletedHumanScoringSheetJsonLoader()
    with pytest.raises(ValueError, match="absolute pathlib.Path"):
        loader.load(Path("completed.json"))
    with pytest.raises(ValueError, match="absolute pathlib.Path"):
        loader.load(str(tmp_path / "completed.json"))  # type: ignore[arg-type]
