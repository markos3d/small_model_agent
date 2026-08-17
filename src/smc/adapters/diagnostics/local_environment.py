import os
import sys
from pathlib import Path

from smc.application.dto import DiagnosticCheck, DiagnosticConfiguration, DiagnosticStatus


class LocalEnvironmentProbe:
    def inspect(
        self,
        root: Path,
        configuration: DiagnosticConfiguration | None,
    ) -> tuple[DiagnosticCheck, ...]:
        checks = [self._python_check(), self._project_path_check(root)]
        if configuration is not None:
            checks.extend(
                (
                    self._repository_root_check(configuration.project_root),
                    self._runtime_directory_check(configuration.project_root),
                    self._sqlite_path_check(configuration.sqlite_path),
                    self._benchmark_traces_path_check(configuration.benchmark_traces_path),
                    self._traversal_check(configuration.project_root),
                )
            )
        return tuple(checks)

    @staticmethod
    def _python_check() -> DiagnosticCheck:
        supported = sys.version_info >= (3, 12)
        return DiagnosticCheck(
            name="python-runtime",
            status=DiagnosticStatus.PASSED if supported else DiagnosticStatus.FAILED,
            message=f"Python {sys.version.split()[0]} is running",
            corrective_action=(
                None if supported else "Install and run SMC with Python 3.12 or newer."
            ),
        )

    @staticmethod
    def _project_path_check(root: Path) -> DiagnosticCheck:
        supported = root.is_dir() and os.access(root, os.R_OK)
        return DiagnosticCheck(
            name="project-path",
            status=DiagnosticStatus.PASSED if supported else DiagnosticStatus.FAILED,
            message=(
                f"Project path is readable: {root}"
                if supported
                else f"Project path is missing, not a directory, or unreadable: {root}"
            ),
            corrective_action=(
                None if supported else "Pass a readable project directory to `smc doctor`."
            ),
        )

    @staticmethod
    def _repository_root_check(root: Path) -> DiagnosticCheck:
        supported = root.is_dir() and os.access(root, os.R_OK)
        return DiagnosticCheck(
            name="configured-repository-root",
            status=DiagnosticStatus.PASSED if supported else DiagnosticStatus.FAILED,
            message=(
                f"Configured repository root is readable: {root}"
                if supported
                else f"Configured repository root is invalid or unreadable: {root}"
            ),
            corrective_action=(
                None
                if supported
                else "Set `project.root` to an existing readable repository directory."
            ),
        )

    @staticmethod
    def _runtime_directory_check(root: Path) -> DiagnosticCheck:
        runtime = root / ".smc"
        supported = runtime.is_dir() and os.access(runtime, os.R_OK) and os.access(runtime, os.W_OK)
        return DiagnosticCheck(
            name="runtime-directory",
            status=DiagnosticStatus.PASSED if supported else DiagnosticStatus.FAILED,
            message=(
                f"Runtime directory is readable and writable: {runtime}"
                if supported
                else f"Runtime directory is missing, invalid, or not writable: {runtime}"
            ),
            corrective_action=(
                None
                if supported
                else (
                    "Run `smc init` and ensure the configured repository `.smc` "
                    "directory is writable."
                )
            ),
        )

    @staticmethod
    def _database_path_is_ready(path: Path) -> bool:
        parent = path.parent
        parent_ready = parent.is_dir() and os.access(parent, os.R_OK) and os.access(parent, os.W_OK)
        path_ready = not path.exists() or (
            path.is_file() and os.access(path, os.R_OK) and os.access(path, os.W_OK)
        )
        return parent_ready and path_ready

    @staticmethod
    def _sqlite_path_check(path: Path) -> DiagnosticCheck:
        supported = LocalEnvironmentProbe._database_path_is_ready(path)
        return DiagnosticCheck(
            name="sqlite-path",
            status=DiagnosticStatus.PASSED if supported else DiagnosticStatus.FAILED,
            message=(
                f"SQLite path and parent are accessible: {path}"
                if supported
                else f"SQLite path or its parent is inaccessible: {path}"
            ),
            corrective_action=(
                None
                if supported
                else "Set `storage.path` to a database file in a readable, writable directory."
            ),
        )

    @staticmethod
    def _benchmark_traces_path_check(path: Path) -> DiagnosticCheck:
        supported = LocalEnvironmentProbe._database_path_is_ready(path)
        return DiagnosticCheck(
            name="benchmark-traces-path",
            status=DiagnosticStatus.PASSED if supported else DiagnosticStatus.FAILED,
            message=(
                f"Benchmark trace database path and parent are accessible: {path}"
                if supported
                else f"Benchmark trace database path or its parent is inaccessible: {path}"
            ),
            corrective_action=(
                None
                if supported
                else (
                    "Set `storage.benchmark_traces_path` to a database file in a "
                    "readable, writable directory."
                )
            ),
        )

    @staticmethod
    def _traversal_check(root: Path) -> DiagnosticCheck:
        try:
            with os.scandir(root) as entries:
                next(entries, None)
        except OSError as error:
            return DiagnosticCheck(
                name="repository-traversal",
                status=DiagnosticStatus.FAILED,
                message=f"Repository traversal cannot start: {error}",
                corrective_action=(
                    "Grant directory-listing access to the configured repository root."
                ),
            )
        return DiagnosticCheck(
            name="repository-traversal",
            status=DiagnosticStatus.PASSED,
            message="Repository traversal can start without analyzing source files",
        )
