from pathlib import Path
from typing import Protocol

from smc.application.dto import DiagnosticReport


class DiagnosticProbePort(Protocol):
    def run(self, root: Path) -> DiagnosticReport: ...
