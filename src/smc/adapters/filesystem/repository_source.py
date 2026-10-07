from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from smc.adapters.filesystem.file_inspection import inspect_text_file
from smc.adapters.filesystem.ignore_rules import RepositoryIgnoreRules
from smc.application.ports.source_repository import (
    SkippedSource,
    SourceDocument,
    SourceEntry,
    SourceScanResult,
    SourceSkipReason,
)


class FilesystemSourceRepository:
    def __init__(
        self,
        root: Path,
        *,
        max_file_size_bytes: int = 2 * 1024 * 1024,
        allow_internal_symlinks: bool = True,
    ) -> None:
        if max_file_size_bytes <= 0:
            raise ValueError("max_file_size_bytes must be positive")
        self._root = root.resolve(strict=True)
        if not self._root.is_dir():
            raise ValueError(f"repository root is not a directory: {root}")
        self._max_file_size_bytes = max_file_size_bytes
        self._allow_internal_symlinks = allow_internal_symlinks

    def scan(self) -> SourceScanResult:
        rules = RepositoryIgnoreRules(self._root)
        documents: list[SourceDocument] = []
        skipped: list[SkippedSource] = []
        self._walk(
            logical_directory=self._root,
            rules=rules,
            ancestor_targets=(self._root,),
            documents=documents,
            skipped=skipped,
        )
        documents.sort(key=lambda document: document.relative_path)
        skipped.sort(key=lambda item: (item.relative_path, item.reason.value, item.detail))
        return SourceScanResult(tuple(documents), tuple(skipped))

    def entries(self) -> Iterable[SourceEntry]:
        return tuple(document.entry for document in self.scan().documents)

    def read_text(self, entry: SourceEntry) -> str:
        target = entry.absolute_path.resolve(strict=True)
        if not target.is_relative_to(self._root):
            raise ValueError(f"source path resolves outside repository root: {entry.relative_path}")
        text, failure = inspect_text_file(
            target,
            max_size_bytes=self._max_file_size_bytes,
        )
        if failure is not None:
            raise ValueError(f"{entry.relative_path}: {failure.reason.value}: {failure.detail}")
        assert text is not None
        return text

    def _walk(
        self,
        *,
        logical_directory: Path,
        rules: RepositoryIgnoreRules,
        ancestor_targets: tuple[Path, ...],
        documents: list[SourceDocument],
        skipped: list[SkippedSource],
    ) -> None:
        try:
            children = sorted(logical_directory.iterdir(), key=lambda path: path.name)
        except OSError as exc:
            relative_path = self._relative_path(logical_directory)
            skipped.append(SkippedSource(relative_path, SourceSkipReason.UNREADABLE, str(exc)))
            return

        for child in children:
            relative_path = self._relative_path(child)
            is_symlink = child.is_symlink() or child.is_junction()
            try:
                resolved = child.resolve(strict=True)
            except RuntimeError:
                skipped.append(
                    SkippedSource(
                        relative_path,
                        SourceSkipReason.SYMLINK_CYCLE,
                        "symlink target cannot be resolved because it creates a cycle",
                    )
                )
                continue
            except OSError as exc:
                skipped.append(SkippedSource(relative_path, SourceSkipReason.UNREADABLE, str(exc)))
                continue

            if not resolved.is_relative_to(self._root):
                skipped.append(
                    SkippedSource(
                        relative_path,
                        SourceSkipReason.SYMLINK_OUTSIDE_ROOT,
                        "path target resolves outside repository root",
                    )
                )
                continue

            if is_symlink:
                symlink_failure = self._validate_symlink(resolved, ancestor_targets)
                if symlink_failure is not None:
                    skipped.append(
                        SkippedSource(relative_path, symlink_failure[0], symlink_failure[1])
                    )
                    continue

            try:
                is_directory = resolved.is_dir()
            except OSError as exc:
                skipped.append(SkippedSource(relative_path, SourceSkipReason.UNREADABLE, str(exc)))
                continue

            ignore = rules.decision(relative_path, is_directory=is_directory)
            if ignore is not None:
                skipped.append(SkippedSource(relative_path, ignore.reason, ignore.detail))
                continue

            resolved_relative_path = resolved.relative_to(self._root).as_posix()
            if resolved_relative_path != relative_path:
                target_ignore = rules.decision(
                    resolved_relative_path,
                    is_directory=is_directory,
                )
                if target_ignore is not None:
                    skipped.append(
                        SkippedSource(
                            relative_path,
                            target_ignore.reason,
                            f"symlink target {resolved_relative_path} is excluded: "
                            f"{target_ignore.detail}",
                        )
                    )
                    continue

            if is_directory:
                self._walk(
                    logical_directory=child,
                    rules=rules.with_gitignore(child, relative_path),
                    ancestor_targets=(*ancestor_targets, resolved),
                    documents=documents,
                    skipped=skipped,
                )
                continue

            self._inspect_file(child, resolved, relative_path, documents, skipped)

    def _validate_symlink(
        self,
        resolved: Path,
        ancestor_targets: tuple[Path, ...],
    ) -> tuple[SourceSkipReason, str] | None:
        if not resolved.is_relative_to(self._root):
            return (
                SourceSkipReason.SYMLINK_OUTSIDE_ROOT,
                "symlink target resolves outside repository root",
            )
        if not self._allow_internal_symlinks:
            return SourceSkipReason.SYMLINK_DISABLED, "symlink traversal is disabled"
        if resolved.is_dir() and resolved in ancestor_targets:
            return SourceSkipReason.SYMLINK_CYCLE, "symlink creates a directory cycle"
        return None

    def _inspect_file(
        self,
        logical_path: Path,
        resolved_path: Path,
        relative_path: str,
        documents: list[SourceDocument],
        skipped: list[SkippedSource],
    ) -> None:
        try:
            size_bytes = resolved_path.stat().st_size
        except OSError as exc:
            skipped.append(SkippedSource(relative_path, SourceSkipReason.UNREADABLE, str(exc)))
            return

        text, failure = inspect_text_file(
            resolved_path,
            max_size_bytes=self._max_file_size_bytes,
        )
        if failure is not None:
            skipped.append(SkippedSource(relative_path, failure.reason, failure.detail, size_bytes))
            return
        assert text is not None
        documents.append(
            SourceDocument(
                SourceEntry(relative_path, logical_path.absolute(), size_bytes),
                text,
            )
        )

    def _relative_path(self, path: Path) -> str:
        return path.relative_to(self._root).as_posix()
