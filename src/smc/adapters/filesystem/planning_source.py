"""Read indexed source snapshots and bounded instructions for selected source scopes."""

import hashlib
import json
import re
from pathlib import Path, PurePosixPath

from pathspec import PathSpec
from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from smc.application.plan_repository_task import PlanningFailure
from smc.domain.fingerprint import SourceFingerprint


class IndexedPlanningSource:
    def __init__(self, root: Path, fingerprints: tuple[SourceFingerprint, ...]) -> None:
        self._root = root.resolve(strict=True)
        self._fingerprints = {item.path: item for item in fingerprints}

    def _read(self, relative: str, maximum: int) -> str:
        try:
            path = (self._root / relative).resolve(strict=True)
            if not path.is_relative_to(self._root) or not path.is_file():
                raise PlanningFailure("source_unavailable")
            with path.open("rb") as handle:
                data = handle.read(maximum + 1)
        except OSError as error:
            raise PlanningFailure("source_unavailable") from error
        if len(data) > maximum:
            raise PlanningFailure("source_unavailable")
        try:
            return data.decode("utf-8-sig")
        except UnicodeError as error:
            raise PlanningFailure("source_unavailable") from error

    def read(self, path: str) -> str:
        fingerprint = self._fingerprints[path]
        text = self._read(path, 2_097_152)
        if hashlib.sha256(text.encode("utf-8")).hexdigest() != fingerprint.digest:
            raise PlanningFailure("source_changed")
        return text

    def instructions(self, paths: tuple[str, ...] = ()) -> str:
        scopes: dict[str, set[str]] = {"AGENTS.md": set(paths)}
        for path in paths:
            relative = PurePosixPath(path)
            if relative.is_absolute() or ".." in relative.parts or "\\" in path or ":" in path:
                raise PlanningFailure("source_unavailable")
            for parent in relative.parents:
                scopes.setdefault((parent / "AGENTS.md").as_posix(), set()).add(path)
        documents: list[dict[str, object]] = []
        remaining = 131072
        for path in sorted(scopes, key=lambda value: (len(PurePosixPath(value).parts), value)):
            try:
                (self._root / path).lstat()
            except FileNotFoundError:
                continue
            except OSError as error:
                raise PlanningFailure("source_unavailable") from error
            content = self._read(path, remaining)
            remaining -= len(content.encode("utf-8"))
            documents.append(
                {
                    "path": path,
                    "applies_to": sorted(scopes[path]),
                    "content": content,
                    "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                }
            )
        references = sorted(
            {
                match
                for document in documents
                for match in re.findall(
                    r"\]\(([^)]+\.instructions\.md)\)", str(document["content"])
                )
                if match.startswith(".github/instructions/")
            }
        )
        if len(references) > 32:
            raise PlanningFailure("source_unavailable")
        for path in references:
            relative = PurePosixPath(path)
            if ".." in relative.parts or "\\" in path or ":" in path:
                raise PlanningFailure("source_unavailable")
            content = self._read(path, remaining)
            remaining -= len(content.encode("utf-8"))
            parts = content.split("---", 2)
            if len(parts) != 3 or parts[0].strip():
                raise PlanningFailure("source_unavailable")
            try:
                metadata = YAML(typ="safe").load(parts[1])
            except YAMLError as error:
                raise PlanningFailure("source_unavailable") from error
            if not isinstance(metadata, dict) or not isinstance(metadata.get("applyTo"), str):
                raise PlanningFailure("source_unavailable")
            globs = [value.strip() for value in metadata["applyTo"].split(",")]
            if any(not value or value.startswith("!") for value in globs):
                raise PlanningFailure("source_unavailable")
            spec = PathSpec.from_lines("gitwildmatch", globs)
            applicable = sorted(path for path in paths if spec.match_file(path))
            if applicable:
                documents.append(
                    {
                        "path": path,
                        "applies_to": applicable,
                        "content": content,
                        "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest(),
                    }
                )
        return json.dumps(
            {
                "instructions": documents,
                "root_instructions_present": any(item["path"] == "AGENTS.md" for item in documents),
            },
            ensure_ascii=False,
        )
