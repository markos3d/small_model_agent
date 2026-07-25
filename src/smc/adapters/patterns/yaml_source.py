from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from smc.domain.errors import PatternValidationError, PatternValidationIssue
from smc.domain.pattern import Pattern

_METADATA_FIELDS = frozenset(
    {
        "id",
        "name",
        "status",
        "quality",
        "intents",
        "stack",
        "source",
        "allowed_copy",
        "prohibited_copy",
        "constraints",
        "valid_from",
        "valid_until",
        "replacement_id",
    }
)


class YamlPatternSource:
    def __init__(self, project_root: Path, location: Path) -> None:
        self._project_root = project_root.resolve()
        self._location = location

    def load(self) -> tuple[Pattern, ...]:
        issues: list[PatternValidationIssue] = []
        candidates = self._discover(issues)
        patterns: list[Pattern] = []

        for metadata_path, path, library_stack in candidates:
            pattern = self._load_pattern(metadata_path, path, library_stack, issues)
            if pattern is not None:
                patterns.append(pattern)

        patterns.sort(key=lambda pattern: (pattern.id, pattern.metadata_path))
        self._report_duplicate_identifiers(patterns, issues)
        if issues:
            raise PatternValidationError(tuple(issues))
        return tuple(patterns)

    def _discover(
        self,
        issues: list[PatternValidationIssue],
    ) -> tuple[tuple[str, Path, str], ...]:
        if not self._location.exists():
            return ()
        location_path = self._display_path(self._location)
        try:
            resolved_location = self._location.resolve(strict=True)
        except OSError as error:
            issues.append(
                PatternValidationIssue(
                    path=location_path,
                    code="unreadable_pattern_location",
                    message=str(error),
                )
            )
            return ()
        if not resolved_location.is_relative_to(self._project_root):
            issues.append(
                PatternValidationIssue(
                    path=location_path,
                    code="invalid_pattern_location",
                    message="configured pattern location resolves outside the project root",
                )
            )
            return ()
        if not self._location.is_dir():
            issues.append(
                PatternValidationIssue(
                    path=location_path,
                    code="invalid_pattern_location",
                    message="configured pattern location must be a directory",
                )
            )
            return ()
        try:
            discovered = tuple(self._location.rglob("*"))
        except OSError as error:
            issues.append(
                PatternValidationIssue(
                    path=location_path,
                    code="unreadable_pattern_location",
                    message=str(error),
                )
            )
            return ()

        candidates: dict[str, tuple[Path, str]] = {}
        for path in discovered:
            if not path.is_file() or path.name != "pattern.yaml":
                continue
            layout = path.relative_to(self._location).parts
            if len(layout) != 3 or not all(_is_path_identifier(part) for part in layout[:-1]):
                issues.append(
                    PatternValidationIssue(
                        path=self._display_path(path),
                        code="invalid_pattern_layout",
                        message=(
                            "pattern metadata must use "
                            "<pattern-location>/<stack>/<pattern>/pattern.yaml"
                        ),
                    )
                )
                continue
            normalized = self._validated_path(path, issues, code="invalid_metadata_path")
            if normalized is not None:
                candidates.setdefault(normalized, (path, layout[0]))
        return tuple(
            (metadata_path, path, library_stack)
            for metadata_path, (path, library_stack) in sorted(candidates.items())
        )

    def _load_pattern(
        self,
        metadata_path: str,
        path: Path,
        library_stack: str,
        issues: list[PatternValidationIssue],
    ) -> Pattern | None:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            issues.append(
                PatternValidationIssue(
                    path=metadata_path,
                    code="unreadable_metadata",
                    message=str(error),
                )
            )
            return None

        metadata = self._parse_metadata(metadata_path, text, issues)
        if metadata is None:
            return None
        unknown = sorted(str(field) for field in metadata if field not in _METADATA_FIELDS)
        if unknown:
            issues.append(
                PatternValidationIssue(
                    path=metadata_path,
                    code="unknown_metadata_fields",
                    message=f"unknown fields: {', '.join(unknown)}",
                )
            )
            return None

        source_paths = self._discover_source_paths(path, issues)
        try:
            pattern = Pattern.model_validate(
                {
                    **metadata,
                    "metadata_path": metadata_path,
                    "source_paths": source_paths,
                }
            )
            if library_stack not in pattern.stack:
                issues.append(
                    PatternValidationIssue(
                        path=metadata_path,
                        code="invalid_pattern",
                        message=(
                            f"stack: metadata must constrain its library stack '{library_stack}'"
                        ),
                    )
                )
                return None
            return pattern
        except ValidationError as error:
            for detail in error.errors(include_url=False):
                location = ".".join(str(part) for part in detail["loc"]) or "metadata"
                issues.append(
                    PatternValidationIssue(
                        path=metadata_path,
                        code="invalid_pattern",
                        message=f"{location}: {detail['msg']}",
                    )
                )
            return None

    @staticmethod
    def _parse_metadata(
        metadata_path: str,
        text: str,
        issues: list[PatternValidationIssue],
    ) -> Mapping[str, Any] | None:
        yaml = YAML(typ="safe")
        yaml.allow_duplicate_keys = False
        try:
            metadata = yaml.load(text)
        except YAMLError as error:
            issues.append(
                PatternValidationIssue(
                    path=metadata_path,
                    code="malformed_pattern_yaml",
                    message=str(error),
                )
            )
            return None
        if not isinstance(metadata, Mapping):
            issues.append(
                PatternValidationIssue(
                    path=metadata_path,
                    code="invalid_pattern_yaml",
                    message="pattern YAML must be a mapping",
                )
            )
            return None
        return metadata

    def _discover_source_paths(
        self,
        metadata_file: Path,
        issues: list[PatternValidationIssue],
    ) -> tuple[str, ...]:
        try:
            siblings = tuple(metadata_file.parent.iterdir())
        except OSError as error:
            issues.append(
                PatternValidationIssue(
                    path=self._display_path(metadata_file.parent),
                    code="unreadable_pattern_directory",
                    message=str(error),
                )
            )
            return ()
        source_paths: list[str] = []
        for path in siblings:
            if not path.is_file() or path.name == "pattern.yaml":
                continue
            normalized = self._validated_path(path, issues, code="invalid_source_path")
            if normalized is not None:
                source_paths.append(normalized)
        return tuple(sorted(set(source_paths)))

    def _validated_path(
        self,
        path: Path,
        issues: list[PatternValidationIssue],
        *,
        code: str,
    ) -> str | None:
        display_path = self._display_path(path)
        try:
            resolved = path.resolve(strict=True)
        except OSError as error:
            issues.append(PatternValidationIssue(path=display_path, code=code, message=str(error)))
            return None
        if not resolved.is_relative_to(self._project_root):
            issues.append(
                PatternValidationIssue(
                    path=display_path,
                    code=code,
                    message="pattern file resolves outside the project root",
                )
            )
            return None
        return resolved.relative_to(self._project_root).as_posix()

    @staticmethod
    def _report_duplicate_identifiers(
        patterns: list[Pattern],
        issues: list[PatternValidationIssue],
    ) -> None:
        paths_by_id: dict[str, list[str]] = {}
        for pattern in patterns:
            paths_by_id.setdefault(pattern.id, []).append(pattern.metadata_path)
        for identifier, paths in sorted(paths_by_id.items()):
            if len(paths) < 2:
                continue
            ordered_paths = tuple(sorted(paths))
            message = f"identifier '{identifier}' is also defined in " + ", ".join(ordered_paths)
            issues.extend(
                PatternValidationIssue(
                    path=path,
                    code="duplicate_pattern_identifier",
                    message=message,
                )
                for path in ordered_paths
            )

    def _display_path(self, path: Path) -> str:
        try:
            return path.relative_to(self._project_root).as_posix()
        except ValueError:
            return path.as_posix()


def _is_path_identifier(value: str) -> bool:
    return bool(value) and all(
        character.isascii() and (character.isalnum() or character in {"_", ".", "-"})
        for character in value
    )
