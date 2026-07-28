from __future__ import annotations

from io import StringIO
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from smc.domain.pattern import Pattern


class FilesystemPatternProposalSupport:
    """Render metadata and inspect destinations without mutating the repository."""

    def __init__(self, project_root: Path) -> None:
        self._project_root = project_root.resolve(strict=True)

    def destination_exists(self, relative_path: str) -> bool:
        destination = self._resolve(relative_path)
        return destination.exists()

    def render_metadata(self, pattern: Pattern) -> str:
        metadata: dict[str, Any] = {
            "id": pattern.id,
            "name": pattern.name,
            "status": pattern.status.value,
            "quality": pattern.quality.value,
            "intents": list(pattern.intents),
            "stack": dict(pattern.stack),
            "source": {
                "repository": pattern.source.repository,
                "commit": pattern.source.commit,
            },
            "allowed_copy": list(pattern.allowed_copy),
            "prohibited_copy": list(pattern.prohibited_copy),
            "constraints": list(pattern.constraints),
        }
        output = StringIO()
        yaml = YAML()
        yaml.default_flow_style = False
        yaml.dump(metadata, output)
        return output.getvalue()

    def _resolve(self, relative_path: str) -> Path:
        destination = (self._project_root / relative_path).resolve()
        if not destination.is_relative_to(self._project_root):
            raise ValueError("proposal destination must remain inside the project root")
        return destination
