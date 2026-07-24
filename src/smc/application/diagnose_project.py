from pathlib import Path

from smc.application.dto import DiagnosticReport
from smc.application.ports.diagnostic_probe import DiagnosticProbePort


class DiagnoseProject:
    def __init__(self, probe: DiagnosticProbePort) -> None:
        self._probe = probe

    def execute(self, root: Path) -> DiagnosticReport:
        return self._probe.run(root)
