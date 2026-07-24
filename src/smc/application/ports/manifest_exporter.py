from pathlib import Path
from typing import Protocol

from smc.domain.export import RepositoryAnalysisExport


class ManifestExporterPort(Protocol):
    def export(
        self,
        analysis: RepositoryAnalysisExport,
        destination: Path,
    ) -> tuple[Path, ...]: ...
