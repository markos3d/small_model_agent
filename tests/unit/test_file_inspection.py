import os
import stat
from pathlib import Path

import pytest

from smc.adapters.filesystem.file_inspection import inspect_text_file
from smc.application.ports.source_repository import SourceSkipReason


def test_file_growing_after_stat_is_rejected(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "growing.txt"
    path.write_bytes(b"small")
    original_open = Path.open

    def grow_before_open(candidate, *args, **kwargs):
        if candidate == path:
            with original_open(candidate, "wb") as stream:
                stream.write(b"larger than the limit")
        return original_open(candidate, *args, **kwargs)

    monkeypatch.setattr(Path, "open", grow_before_open)

    text, failure = inspect_text_file(path, max_size_bytes=5)

    assert text is None
    assert failure is not None
    assert failure.reason is SourceSkipReason.FILE_TOO_LARGE


def test_special_file_is_rejected_without_opening(tmp_path: Path, monkeypatch) -> None:
    path = tmp_path / "pipe"
    original_stat = Path.stat
    original_open = Path.open

    def special_stat(candidate, *args, **kwargs):
        if candidate == path:
            return os.stat_result((stat.S_IFIFO, 0, 0, 1, 0, 0, 0, 0, 0, 0))
        return original_stat(candidate, *args, **kwargs)

    def unexpected_open(candidate, *args, **kwargs):
        if candidate == path:
            pytest.fail("opening a FIFO can block the repository scan")
        return original_open(candidate, *args, **kwargs)

    with monkeypatch.context() as scoped:
        scoped.setattr(Path, "stat", special_stat)
        scoped.setattr(Path, "open", unexpected_open)
        text, failure = inspect_text_file(path, max_size_bytes=5)

    assert text is None
    assert failure is not None
    assert failure.reason is SourceSkipReason.UNREADABLE


@pytest.mark.parametrize("content", [b"", b"1234", b"12345"])
def test_regular_file_at_or_below_limit_is_read(tmp_path: Path, content: bytes) -> None:
    path = tmp_path / "source.txt"
    path.write_bytes(content)

    assert inspect_text_file(path, max_size_bytes=5) == (content.decode(), None)
