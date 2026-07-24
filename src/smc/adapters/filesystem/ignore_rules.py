from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pathspec import GitIgnoreSpec

from smc.application.ports.source_repository import SourceSkipReason

BUILT_IN_EXCLUDED_DIRECTORIES = frozenset(
    {
        ".angular",
        ".cache",
        ".git",
        ".gradle",
        ".m2",
        ".mypy_cache",
        ".next",
        ".nox",
        ".npm",
        ".nuxt",
        ".parcel-cache",
        ".pnpm-store",
        ".pytest_cache",
        ".ruff_cache",
        ".smc",
        ".tox",
        ".turbo",
        ".venv",
        ".yarn",
        "__pycache__",
        "build",
        "coverage",
        "dist",
        "htmlcov",
        "node_modules",
        "target",
        "venv",
    }
)

BUILT_IN_EXCLUDED_FILES = frozenset(
    {
        ".coverage",
        "coverage-final.json",
        "coverage.json",
        "coverage.xml",
    }
)


@dataclass(frozen=True)
class IgnoreDecision:
    reason: SourceSkipReason
    detail: str


class RepositoryIgnoreRules:
    def __init__(self, root: Path) -> None:
        root_gitignore = self._load(root / ".gitignore")
        self._gitignores = (("", root_gitignore),) if root_gitignore is not None else ()
        self._smcignore = self._load(root / ".smcignore")

    def with_gitignore(self, directory: Path, relative_directory: str) -> RepositoryIgnoreRules:
        spec = self._load(directory / ".gitignore")
        if spec is None:
            return self
        rules = object.__new__(RepositoryIgnoreRules)
        rules._gitignores = (*self._gitignores, (relative_directory, spec))
        rules._smcignore = self._smcignore
        return rules

    def decision(self, relative_path: str, *, is_directory: bool) -> IgnoreDecision | None:
        parts = relative_path.split("/")
        directory_parts = parts if is_directory else parts[:-1]
        if any(part in BUILT_IN_EXCLUDED_DIRECTORIES for part in directory_parts):
            return IgnoreDecision(
                SourceSkipReason.BUILT_IN_EXCLUSION,
                "path matches a built-in excluded directory",
            )
        if not is_directory and parts[-1] in BUILT_IN_EXCLUDED_FILES:
            return IgnoreDecision(
                SourceSkipReason.BUILT_IN_EXCLUSION,
                "path matches a built-in excluded coverage file",
            )

        match_path = f"{relative_path}/" if is_directory else relative_path
        gitignore_source = self._gitignore_source(match_path)
        if gitignore_source is not None:
            return IgnoreDecision(
                SourceSkipReason.GITIGNORE,
                f"path is excluded by {gitignore_source}",
            )
        if self._smcignore is not None and self._smcignore.match_file(match_path):
            return IgnoreDecision(
                SourceSkipReason.SMCIGNORE,
                "path is excluded by .smcignore",
            )
        return None

    def _gitignore_source(self, relative_path: str) -> str | None:
        ignored = False
        source: str | None = None
        for base, spec in self._gitignores:
            if base:
                prefix = f"{base}/"
                if not relative_path.startswith(prefix):
                    continue
                local_path = relative_path.removeprefix(prefix)
            else:
                local_path = relative_path
            result = spec.check_file(local_path)
            if result.include is not None:
                ignored = result.include
                source = f"{base}/.gitignore" if base else ".gitignore"
        return source if ignored else None

    @staticmethod
    def _load(path: Path) -> GitIgnoreSpec | None:
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            return None
        return GitIgnoreSpec.from_lines(lines)
