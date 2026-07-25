from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from smc.domain.errors import KnowledgeValidationError, KnowledgeValidationIssue
from smc.domain.knowledge import KnowledgeItem, KnowledgeOrigin

_FRONT_MATTER_FIELDS = frozenset(
    {
        "id",
        "kind",
        "priority",
        "status",
        "scope",
        "tags",
        "valid_from",
        "valid_until",
    }
)


class MarkdownKnowledgeSource:
    def __init__(
        self,
        project_root: Path,
        locations: Mapping[KnowledgeOrigin, Path],
    ) -> None:
        self._project_root = project_root.resolve()
        self._locations = tuple(sorted(locations.items(), key=lambda item: item[0].value))

    def load(self) -> tuple[KnowledgeItem, ...]:
        issues: list[KnowledgeValidationIssue] = []
        candidates = self._discover(issues)
        items: list[KnowledgeItem] = []

        for source, path, origin in candidates:
            item = self._load_item(source, path, origin, issues)
            if item is not None:
                items.append(item)

        items.sort(key=lambda item: (item.id, item.source))
        self._report_duplicate_identifiers(items, issues)
        if issues:
            raise KnowledgeValidationError(tuple(issues))
        return tuple(items)

    def _discover(
        self,
        issues: list[KnowledgeValidationIssue],
    ) -> tuple[tuple[str, Path, KnowledgeOrigin], ...]:
        candidates: dict[str, tuple[Path, KnowledgeOrigin]] = {}
        for origin, location in self._locations:
            if not location.exists():
                continue
            source = self._display_path(location)
            try:
                resolved_location = location.resolve(strict=True)
            except OSError as error:
                issues.append(
                    KnowledgeValidationIssue(
                        path=source,
                        code="unreadable_knowledge_location",
                        message=str(error),
                    )
                )
                continue
            if not resolved_location.is_relative_to(self._project_root):
                issues.append(
                    KnowledgeValidationIssue(
                        path=source,
                        code="invalid_knowledge_location",
                        message="configured knowledge location resolves outside the project root",
                    )
                )
                continue
            if not location.is_dir():
                issues.append(
                    KnowledgeValidationIssue(
                        path=source,
                        code="invalid_knowledge_location",
                        message="configured knowledge location must be a directory",
                    )
                )
                continue
            try:
                paths = tuple(location.rglob("*"))
            except OSError as error:
                issues.append(
                    KnowledgeValidationIssue(
                        path=source,
                        code="unreadable_knowledge_location",
                        message=str(error),
                    )
                )
                continue
            for path in paths:
                if not path.is_file() or path.suffix.lower() != ".md":
                    continue
                normalized = self._validated_source_path(path, issues)
                if normalized is not None:
                    candidates.setdefault(normalized, (path, origin))
        return tuple(
            (source, path, origin) for source, (path, origin) in sorted(candidates.items())
        )

    def _validated_source_path(
        self, path: Path, issues: list[KnowledgeValidationIssue]
    ) -> str | None:
        display_path = self._display_path(path)
        try:
            resolved = path.resolve(strict=True)
        except OSError as error:
            issues.append(
                KnowledgeValidationIssue(
                    path=display_path,
                    code="unreadable_source",
                    message=str(error),
                )
            )
            return None
        if not resolved.is_relative_to(self._project_root):
            issues.append(
                KnowledgeValidationIssue(
                    path=display_path,
                    code="invalid_source_path",
                    message="knowledge source resolves outside the project root",
                )
            )
            return None
        return resolved.relative_to(self._project_root).as_posix()

    def _load_item(
        self,
        source: str,
        path: Path,
        origin: KnowledgeOrigin,
        issues: list[KnowledgeValidationIssue],
    ) -> KnowledgeItem | None:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as error:
            issues.append(
                KnowledgeValidationIssue(
                    path=source,
                    code="unreadable_source",
                    message=str(error),
                )
            )
            return None

        parsed = self._parse_front_matter(source, text, issues)
        if parsed is None:
            return None
        metadata, content = parsed
        unknown = sorted(str(field) for field in metadata if field not in _FRONT_MATTER_FIELDS)
        if unknown:
            issues.append(
                KnowledgeValidationIssue(
                    path=source,
                    code="unknown_front_matter_fields",
                    message=f"unknown fields: {', '.join(unknown)}",
                )
            )
            return None
        try:
            return KnowledgeItem.model_validate(
                {
                    **metadata,
                    "content": content,
                    "source": source,
                    "origin": origin,
                }
            )
        except ValidationError as error:
            for detail in error.errors(include_url=False):
                location = ".".join(str(part) for part in detail["loc"]) or "front matter"
                issues.append(
                    KnowledgeValidationIssue(
                        path=source,
                        code="invalid_knowledge_item",
                        message=f"{location}: {detail['msg']}",
                    )
                )
            return None

    @staticmethod
    def _parse_front_matter(
        source: str,
        text: str,
        issues: list[KnowledgeValidationIssue],
    ) -> tuple[Mapping[str, Any], str] | None:
        lines = text.splitlines(keepends=True)
        if not lines or lines[0].rstrip("\r\n") != "---":
            issues.append(
                KnowledgeValidationIssue(
                    path=source,
                    code="missing_front_matter",
                    message="document must begin with a YAML front matter delimiter ('---')",
                )
            )
            return None
        closing_index = next(
            (
                index
                for index, line in enumerate(lines[1:], start=1)
                if line.rstrip("\r\n") == "---"
            ),
            None,
        )
        if closing_index is None:
            issues.append(
                KnowledgeValidationIssue(
                    path=source,
                    code="malformed_front_matter",
                    message="YAML front matter is missing its closing delimiter ('---')",
                )
            )
            return None

        yaml = YAML(typ="safe")
        yaml.allow_duplicate_keys = False
        try:
            metadata = yaml.load("".join(lines[1:closing_index]))
        except YAMLError as error:
            issues.append(
                KnowledgeValidationIssue(
                    path=source,
                    code="malformed_front_matter",
                    message=str(error),
                )
            )
            return None
        if not isinstance(metadata, Mapping):
            issues.append(
                KnowledgeValidationIssue(
                    path=source,
                    code="invalid_front_matter",
                    message="YAML front matter must be a mapping",
                )
            )
            return None
        return metadata, "".join(lines[closing_index + 1 :])

    @staticmethod
    def _report_duplicate_identifiers(
        items: list[KnowledgeItem], issues: list[KnowledgeValidationIssue]
    ) -> None:
        sources_by_id: dict[str, list[str]] = {}
        for item in items:
            sources_by_id.setdefault(item.id, []).append(item.source)
        for identifier, sources in sorted(sources_by_id.items()):
            if len(sources) < 2:
                continue
            ordered_sources = tuple(sorted(sources))
            message = f"identifier '{identifier}' is also defined in " + ", ".join(ordered_sources)
            issues.extend(
                KnowledgeValidationIssue(
                    path=source,
                    code="duplicate_knowledge_identifier",
                    message=message,
                )
                for source in ordered_sources
            )

    def _display_path(self, path: Path) -> str:
        try:
            return path.relative_to(self._project_root).as_posix()
        except ValueError:
            return path.as_posix()
