from __future__ import annotations

import os
from pathlib import Path

import pytest

from smc.adapters.filesystem.repository_source import FilesystemSourceRepository
from smc.application.ports.source_repository import SourceSkipReason


def _write(path: Path, content: str = "source\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _paths(repository: FilesystemSourceRepository) -> list[str]:
    return [document.relative_path for document in repository.scan().documents]


@pytest.mark.parametrize(
    "directory",
    [
        ".git",
        ".smc",
        "node_modules",
        "dist",
        "build",
        "target",
        ".angular",
        "coverage",
        "htmlcov",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".npm",
        ".yarn",
        ".pnpm-store",
    ],
)
def test_built_in_excluded_directories_are_not_returned(
    tmp_path: Path,
    directory: str,
) -> None:
    _write(tmp_path / directory / "excluded.ts")
    _write(tmp_path / "included.ts")

    result = FilesystemSourceRepository(tmp_path).scan()

    assert [document.relative_path for document in result.documents] == ["included.ts"]
    assert any(
        skipped.relative_path == directory and skipped.reason is SourceSkipReason.BUILT_IN_EXCLUSION
        for skipped in result.skipped
    )


def test_file_named_like_an_excluded_directory_is_still_returned(tmp_path: Path) -> None:
    _write(tmp_path / "build")

    assert _paths(FilesystemSourceRepository(tmp_path)) == ["build"]


def test_gitignore_rules_are_respected(tmp_path: Path) -> None:
    _write(tmp_path / ".gitignore", "ignored.ts\nlogs/*.log\n")
    _write(tmp_path / "ignored.ts")
    _write(tmp_path / "logs" / "debug.log")
    _write(tmp_path / "logs" / "keep.txt")

    result = FilesystemSourceRepository(tmp_path).scan()

    assert [document.relative_path for document in result.documents] == [
        ".gitignore",
        "logs/keep.txt",
    ]
    assert {(skipped.relative_path, skipped.reason) for skipped in result.skipped} >= {
        ("ignored.ts", SourceSkipReason.GITIGNORE),
        ("logs/debug.log", SourceSkipReason.GITIGNORE),
    }


def test_nested_gitignore_rules_are_relative_to_their_directory(tmp_path: Path) -> None:
    _write(tmp_path / "feature" / ".gitignore", "*.generated.ts\n")
    _write(tmp_path / "feature" / "api.generated.ts")
    _write(tmp_path / "feature" / "api.ts")
    _write(tmp_path / "other" / "api.generated.ts")

    result = FilesystemSourceRepository(tmp_path).scan()

    assert [document.relative_path for document in result.documents] == [
        "feature/.gitignore",
        "feature/api.ts",
        "other/api.generated.ts",
    ]
    assert result.skipped[0].relative_path == "feature/api.generated.ts"
    assert result.skipped[0].reason is SourceSkipReason.GITIGNORE


def test_smcignore_adds_project_specific_exclusions(tmp_path: Path) -> None:
    _write(tmp_path / ".gitignore", "git-only.ts\n")
    _write(tmp_path / ".smcignore", "project-private/\n*.secret\n")
    _write(tmp_path / "git-only.ts")
    _write(tmp_path / "project-private" / "rules.ts")
    _write(tmp_path / "token.secret")
    _write(tmp_path / "included.ts")

    result = FilesystemSourceRepository(tmp_path).scan()

    assert [document.relative_path for document in result.documents] == [
        ".gitignore",
        ".smcignore",
        "included.ts",
    ]
    reasons = {skipped.relative_path: skipped.reason for skipped in result.skipped}
    assert reasons["git-only.ts"] is SourceSkipReason.GITIGNORE
    assert reasons["project-private"] is SourceSkipReason.SMCIGNORE
    assert reasons["token.secret"] is SourceSkipReason.SMCIGNORE


def test_binary_file_is_skipped_with_reason(tmp_path: Path) -> None:
    (tmp_path / "binary.dat").write_bytes(b"text\x00binary")

    result = FilesystemSourceRepository(tmp_path).scan()

    assert not result.documents
    assert result.skipped[0].reason is SourceSkipReason.BINARY_FILE


def test_oversized_file_is_skipped_with_reason(tmp_path: Path) -> None:
    _write(tmp_path / "large.ts", "12345")

    result = FilesystemSourceRepository(tmp_path, max_file_size_bytes=4).scan()

    assert not result.documents
    assert result.skipped[0].reason is SourceSkipReason.FILE_TOO_LARGE
    assert result.skipped[0].size_bytes == 5


def test_invalid_utf8_file_is_skipped_with_reason(tmp_path: Path) -> None:
    (tmp_path / "invalid.txt").write_bytes(b"valid prefix\xff")

    result = FilesystemSourceRepository(tmp_path).scan()

    assert not result.documents
    assert result.skipped[0].reason is SourceSkipReason.INVALID_UTF8


def test_symlink_escaping_repository_root_is_never_read(tmp_path: Path) -> None:
    root = tmp_path / "repository"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("must not be read", encoding="utf-8")
    link = root / "outside-link.txt"
    _create_symlink_or_skip(link, outside)

    result = FilesystemSourceRepository(root).scan()

    assert not result.documents
    assert result.skipped[0].relative_path == "outside-link.txt"
    assert result.skipped[0].reason is SourceSkipReason.SYMLINK_OUTSIDE_ROOT


def test_internal_symlink_is_read_when_enabled(tmp_path: Path) -> None:
    target = tmp_path / "target.ts"
    _write(target, "internal\n")
    link = tmp_path / "alias.ts"
    _create_symlink_or_skip(link, target)

    result = FilesystemSourceRepository(tmp_path, allow_internal_symlinks=True).scan()

    assert [document.relative_path for document in result.documents] == [
        "alias.ts",
        "target.ts",
    ]
    assert result.documents[0].text == "internal\n"


def test_internal_symlink_is_skipped_when_disabled(tmp_path: Path) -> None:
    target = tmp_path / "target.ts"
    _write(target)
    link = tmp_path / "alias.ts"
    _create_symlink_or_skip(link, target)

    result = FilesystemSourceRepository(tmp_path, allow_internal_symlinks=False).scan()

    assert [document.relative_path for document in result.documents] == ["target.ts"]
    assert result.skipped[0].reason is SourceSkipReason.SYMLINK_DISABLED


def test_paths_are_repository_relative_and_use_forward_slashes(tmp_path: Path) -> None:
    _write(tmp_path / "src" / "feature" / "file.ts")

    result = FilesystemSourceRepository(tmp_path).scan()
    document = result.documents[0]

    assert document.relative_path == "src/feature/file.ts"
    assert not Path(document.relative_path).is_absolute()
    assert "\\" not in document.relative_path


def test_repeated_traversal_has_identical_order_and_results(tmp_path: Path) -> None:
    _write(tmp_path / "z.ts", "z")
    _write(tmp_path / "a" / "b.ts", "b")
    _write(tmp_path / "a" / "a.ts", "a")
    (tmp_path / "binary.bin").write_bytes(b"\x00")
    repository = FilesystemSourceRepository(tmp_path)

    first = repository.scan()
    second = repository.scan()

    assert first == second
    assert [document.relative_path for document in first.documents] == [
        "a/a.ts",
        "a/b.ts",
        "z.ts",
    ]


def _create_symlink_or_skip(link: Path, target: Path) -> None:
    try:
        os.symlink(target, link, target_is_directory=target.is_dir())
    except (NotImplementedError, OSError) as exc:
        pytest.skip(f"symlinks are unavailable in this environment: {exc}")


@pytest.mark.skipif(os.name != "nt", reason="junctions are Windows-specific")
@pytest.mark.parametrize("enabled", [False, True])
def test_internal_junction_obeys_link_policy(tmp_path: Path, enabled: bool) -> None:
    import _winapi

    target = tmp_path / "src"
    _write(target / "source.ts")
    link = tmp_path / "alias"
    _winapi.CreateJunction(str(target), str(link))
    try:
        result = FilesystemSourceRepository(tmp_path, allow_internal_symlinks=enabled).scan()

        expected = ["alias/source.ts", "src/source.ts"] if enabled else ["src/source.ts"]
        assert [document.relative_path for document in result.documents] == expected
        if not enabled:
            assert result.skipped[0].relative_path == "alias"
            assert result.skipped[0].reason is SourceSkipReason.SYMLINK_DISABLED
    finally:
        link.rmdir()


@pytest.mark.skipif(os.name != "nt", reason="junctions are Windows-specific")
def test_junction_to_ancestor_is_skipped_before_traversal(tmp_path: Path, monkeypatch) -> None:
    import _winapi

    _write(tmp_path / "source.ts")
    link = tmp_path / "loop"
    _winapi.CreateJunction(str(tmp_path), str(link))
    original_iterdir = Path.iterdir

    def guard_cycle(path):
        if path == link:
            pytest.fail("the scanner must detect the cycle before entering the junction")
        return original_iterdir(path)

    monkeypatch.setattr(Path, "iterdir", guard_cycle)
    try:
        result = FilesystemSourceRepository(tmp_path).scan()

        assert [document.relative_path for document in result.documents] == ["source.ts"]
        assert result.skipped[0].relative_path == "loop"
        assert result.skipped[0].reason is SourceSkipReason.SYMLINK_CYCLE
    finally:
        link.rmdir()
