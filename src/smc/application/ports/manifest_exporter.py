from pathlib import Path
from typing import Protocol


class ManifestExporterPort(Protocol):
    def export(self, scan_id: str, destination: Path) -> tuple[Path, ...]: ...
