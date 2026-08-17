from pathlib import Path

import pytest

from smc.application.diagnose_project import DiagnoseProject
from smc.application.dto import (
    ConfigurationDiagnosticResult,
    DiagnosticCheck,
    DiagnosticConfiguration,
    DiagnosticFailureKind,
    DiagnosticStatus,
)


def _check(name: str, status: DiagnosticStatus = DiagnosticStatus.PASSED) -> DiagnosticCheck:
    return DiagnosticCheck(
        name=name,
        status=status,
        message=f"{name} message",
        corrective_action="Fix it." if status is DiagnosticStatus.FAILED else None,
    )


class _ConfigurationProbe:
    def __init__(self, failed: bool = False) -> None:
        self._failed = failed

    def inspect(self, root: Path) -> ConfigurationDiagnosticResult:
        status = DiagnosticStatus.FAILED if self._failed else DiagnosticStatus.PASSED
        configuration = None
        if not self._failed:
            configuration = DiagnosticConfiguration(
                root,
                root / ".smc/smc.db",
                root / ".smc/benchmark-traces.db",
                (),
                1,
                True,
            )
        return ConfigurationDiagnosticResult(
            (_check("configuration-file", status),),
            configuration,
        )


class _EnvironmentProbe:
    def __init__(self, failed: bool = False) -> None:
        self._failed = failed

    def inspect(
        self,
        root: Path,
        configuration: DiagnosticConfiguration | None,
    ) -> tuple[DiagnosticCheck, ...]:
        del root, configuration
        return (
            _check("repository-traversal", DiagnosticStatus.FAILED)
            if self._failed
            else _check("python-runtime"),
        )


class _SQLiteProbe:
    def inspect(
        self,
        configuration: DiagnosticConfiguration | None,
    ) -> tuple[DiagnosticCheck, ...]:
        del configuration
        return (_check("sqlite-runtime"),)


def test_failed_check_requires_corrective_action() -> None:
    with pytest.raises(ValueError, match="corrective action"):
        DiagnosticCheck("required", DiagnosticStatus.FAILED, "failed")


@pytest.mark.parametrize(
    ("configuration_failed", "environment_failed", "failure_kind"),
    [
        (False, False, DiagnosticFailureKind.NONE),
        (True, False, DiagnosticFailureKind.INVALID_CONFIGURATION),
        (False, True, DiagnosticFailureKind.REQUIRED_CAPABILITY),
    ],
)
def test_diagnose_project_classifies_failures_and_orders_checks(
    tmp_path: Path,
    configuration_failed: bool,
    environment_failed: bool,
    failure_kind: DiagnosticFailureKind,
) -> None:
    report = DiagnoseProject(
        _ConfigurationProbe(configuration_failed),
        _EnvironmentProbe(environment_failed),
        _SQLiteProbe(),
    ).execute(tmp_path)

    assert report.failure_kind is failure_kind
    assert report.healthy is (failure_kind is DiagnosticFailureKind.NONE)
    positions = [
        DiagnoseProject._ORDER[check.name]  # noqa: SLF001 - verifies the public ordering contract
        for check in report.checks
    ]
    assert positions == sorted(positions)
    assert report.checks[-1].status is DiagnosticStatus.NOT_CONFIGURED
