from __future__ import annotations

from pathlib import Path

import pytest

from smc.adapters.filesystem.repository_context_content import (
    FilesystemRepositoryContextContentReader,
)
from smc.application.ports.repository_context_content import (
    RepositoryContextContent,
    RepositoryContextContentFailure,
)
from smc.domain.context_input import RepositoryContextInputLoadFailureCode


def test_reads_exact_utf8_content_from_normalized_repository_path(tmp_path: Path) -> None:
    root = tmp_path / "repository"
    target = root / "src/customer.ts"
    target.parent.mkdir(parents=True)
    target.write_bytes("export const customer = 'árvíz';\n".encode())

    result = FilesystemRepositoryContextContentReader(root).read("src/customer.ts")

    assert result == RepositoryContextContent(
        relative_path="src/customer.ts",
        text="export const customer = 'árvíz';\n",
    )


@pytest.mark.parametrize(
    ("relative_path", "expected"),
    (
        ("missing.ts", RepositoryContextInputLoadFailureCode.MISSING_INPUT),
        ("src", RepositoryContextInputLoadFailureCode.NON_FILE_INPUT),
        ("../outside.ts", RepositoryContextInputLoadFailureCode.INCONSISTENT_PATH_EVIDENCE),
        ("src\\customer.ts", RepositoryContextInputLoadFailureCode.INCONSISTENT_PATH_EVIDENCE),
    ),
)
def test_rejects_missing_non_file_and_inconsistent_paths(
    tmp_path: Path,
    relative_path: str,
    expected: RepositoryContextInputLoadFailureCode,
) -> None:
    root = tmp_path / "repository"
    (root / "src").mkdir(parents=True)

    result = FilesystemRepositoryContextContentReader(root).read(relative_path)

    assert result == RepositoryContextContentFailure(relative_path, expected)


def test_rejects_invalid_utf8(tmp_path: Path) -> None:
    root = tmp_path / "repository"
    root.mkdir()
    (root / "invalid.ts").write_bytes(b"\xff")

    result = FilesystemRepositoryContextContentReader(root).read("invalid.ts")

    assert result == RepositoryContextContentFailure(
        "invalid.ts",
        RepositoryContextInputLoadFailureCode.INVALID_UTF8,
    )


def test_rejects_input_changed_during_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = tmp_path / "repository"
    root.mkdir()
    target = root / "changed.ts"
    target.write_text("before", encoding="utf-8")
    original_read_bytes = Path.read_bytes

    def read_then_change(path: Path) -> bytes:
        content = original_read_bytes(path)
        path.write_text("changed content", encoding="utf-8")
        return content

    monkeypatch.setattr(Path, "read_bytes", read_then_change)

    result = FilesystemRepositoryContextContentReader(root).read("changed.ts")

    assert result == RepositoryContextContentFailure(
        "changed.ts",
        RepositoryContextInputLoadFailureCode.CHANGED_INPUT,
    )


def test_maps_read_os_errors_without_host_exception_details(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = tmp_path / "repository"
    root.mkdir()
    target = root / "unreadable.ts"
    target.write_text("content", encoding="utf-8")

    def fail_read(path: Path) -> bytes:
        del path
        raise PermissionError("host-specific secret")

    monkeypatch.setattr(Path, "read_bytes", fail_read)

    result = FilesystemRepositoryContextContentReader(root).read("unreadable.ts")

    assert result == RepositoryContextContentFailure(
        "unreadable.ts",
        RepositoryContextInputLoadFailureCode.UNREADABLE_INPUT,
    )


@pytest.mark.skipif(not hasattr(Path, "symlink_to"), reason="symlinks are unavailable")
def test_rejects_repository_escape_and_inconsistent_internal_symlink(
    tmp_path: Path,
) -> None:
    root = tmp_path / "repository"
    root.mkdir()
    outside = tmp_path / "outside.ts"
    outside.write_text("outside", encoding="utf-8")
    internal = root / "target.ts"
    internal.write_text("inside", encoding="utf-8")
    escape_link = root / "escape.ts"
    internal_link = root / "alias.ts"
    try:
        escape_link.symlink_to(outside)
        internal_link.symlink_to(internal)
    except OSError as exc:
        pytest.skip(f"symlink creation unavailable: {exc}")

    reader = FilesystemRepositoryContextContentReader(root)

    assert reader.read("escape.ts") == RepositoryContextContentFailure(
        "escape.ts",
        RepositoryContextInputLoadFailureCode.REPOSITORY_ESCAPE,
    )
    assert reader.read("alias.ts") == RepositoryContextContentFailure(
        "alias.ts",
        RepositoryContextInputLoadFailureCode.INCONSISTENT_PATH_EVIDENCE,
    )
