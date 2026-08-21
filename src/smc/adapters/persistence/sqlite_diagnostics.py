import gc
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory

from smc.adapters.persistence.sqlite_artifact_index import (
    SCHEMA_VERSION,
    SQLiteArtifactIndex,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.dto import DiagnosticCheck, DiagnosticConfiguration, DiagnosticStatus

_EXPECTED_TABLES = {
    "artifacts",
    "fingerprints",
    "parse_results",
    "relationships",
    "scan_fingerprints",
    "scans",
    "schema_version",
}
_EXPECTED_BENCHMARK_TABLES = {
    "agents_md_trace_sets",
    "contextual_completed_human_scoring_sheets",
    "contextual_human_scorer_provenance",
    "manually_selected_files_trace_sets",
    "schema_version",
    "smc_context_packet_trace_sets",
    "user_prompt_only_completed_human_scoring_sheets",
    "user_prompt_only_human_scorer_provenance",
    "user_prompt_only_trace_sets",
}


class SQLiteDiagnosticProbe:
    def inspect(
        self,
        configuration: DiagnosticConfiguration | None,
    ) -> tuple[DiagnosticCheck, ...]:
        checks = [self._runtime_check(), self._fresh_initialization_check()]
        if configuration is not None:
            checks.append(self._schema_check(configuration.sqlite_path))
        checks.append(self._benchmark_fresh_initialization_check())
        if configuration is not None:
            checks.append(self._benchmark_schema_check(configuration.benchmark_traces_path))
        return tuple(checks)

    @staticmethod
    def _runtime_check() -> DiagnosticCheck:
        return DiagnosticCheck(
            name="sqlite-runtime",
            status=DiagnosticStatus.PASSED,
            message=f"SQLite runtime {sqlite3.sqlite_version} is available",
        )

    @staticmethod
    def _fresh_initialization_check() -> DiagnosticCheck:
        try:
            with TemporaryDirectory(prefix="smc-doctor-") as temporary:
                SQLiteArtifactIndex(Path(temporary) / "probe.db").initialize()
                gc.collect()
        except Exception as error:
            return DiagnosticCheck(
                name="sqlite-initialization",
                status=DiagnosticStatus.FAILED,
                message=f"Packaged SQLite migrations cannot initialize a fresh database: {error}",
                corrective_action="Reinstall SMC with all packaged SQLite migrations.",
            )
        return DiagnosticCheck(
            name="sqlite-initialization",
            status=DiagnosticStatus.PASSED,
            message=f"Packaged migrations initialize a fresh schema at version {SCHEMA_VERSION}",
        )

    @staticmethod
    def _benchmark_fresh_initialization_check() -> DiagnosticCheck:
        try:
            with TemporaryDirectory(prefix="smc-doctor-") as temporary:
                SQLiteUserPromptOnlyTraceSetStore(Path(temporary) / "probe.db").initialize()
                gc.collect()
        except Exception as error:
            return DiagnosticCheck(
                name="benchmark-traces-initialization",
                status=DiagnosticStatus.FAILED,
                message=(
                    "Packaged benchmark trace migrations cannot initialize a fresh "
                    f"database: {error}"
                ),
                corrective_action="Reinstall SMC with all packaged benchmark trace migrations.",
            )
        return DiagnosticCheck(
            name="benchmark-traces-initialization",
            status=DiagnosticStatus.PASSED,
            message=(
                "Packaged benchmark trace migrations initialize a fresh schema at "
                f"version {BENCHMARK_TRACE_SCHEMA_VERSION}"
            ),
        )

    @staticmethod
    def _schema_check(path: Path) -> DiagnosticCheck:
        if not path.is_file():
            return DiagnosticCheck(
                name="sqlite-schema",
                status=DiagnosticStatus.FAILED,
                message=f"Configured SQLite database does not exist or is not a file: {path}",
                corrective_action=(
                    "Run `smc init` to create and migrate the configured SQLite database."
                ),
            )
        try:
            SQLiteDiagnosticProbe._inspect_schema(path, SCHEMA_VERSION, _EXPECTED_TABLES)
        except (OSError, sqlite3.Error, RuntimeError, ValueError) as error:
            return DiagnosticCheck(
                name="sqlite-schema",
                status=DiagnosticStatus.FAILED,
                message=f"Configured SQLite schema is incompatible: {error}",
                corrective_action=(
                    "Back up the database, then run `smc init` to migrate it; "
                    "restore a compatible backup if the schema is newer or malformed."
                ),
            )
        return DiagnosticCheck(
            name="sqlite-schema",
            status=DiagnosticStatus.PASSED,
            message=f"Configured SQLite database uses current schema version {SCHEMA_VERSION}",
        )

    @staticmethod
    def _benchmark_schema_check(path: Path) -> DiagnosticCheck:
        if not path.is_file():
            return DiagnosticCheck(
                name="benchmark-traces-schema",
                status=DiagnosticStatus.FAILED,
                message=(
                    f"Configured benchmark trace database does not exist or is not a file: {path}"
                ),
                corrective_action=(
                    "Run `smc init` to create and migrate the configured benchmark trace database."
                ),
            )
        try:
            SQLiteDiagnosticProbe._inspect_schema(
                path,
                BENCHMARK_TRACE_SCHEMA_VERSION,
                _EXPECTED_BENCHMARK_TABLES,
            )
        except (OSError, sqlite3.Error, RuntimeError, ValueError) as error:
            return DiagnosticCheck(
                name="benchmark-traces-schema",
                status=DiagnosticStatus.FAILED,
                message=f"Configured benchmark trace database schema is incompatible: {error}",
                corrective_action=(
                    "Back up the benchmark trace database, then run `smc init` to apply "
                    "forward migrations; restore a compatible backup if the schema is "
                    "newer or malformed."
                ),
            )
        return DiagnosticCheck(
            name="benchmark-traces-schema",
            status=DiagnosticStatus.PASSED,
            message=(
                "Configured benchmark trace database uses current schema version "
                f"{BENCHMARK_TRACE_SCHEMA_VERSION}"
            ),
        )

    @staticmethod
    def _inspect_schema(path: Path, supported_version: int, expected_tables: set[str]) -> None:
        uri = f"{path.resolve().as_uri()}?mode=ro"
        with sqlite3.connect(uri, uri=True) as connection:
            table_rows = connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
            tables = {str(row[0]) for row in table_rows}
            if "schema_version" not in tables:
                raise RuntimeError("schema_version table is missing")
            versions = {
                int(row[0])
                for row in connection.execute("SELECT version FROM schema_version ORDER BY version")
            }
            if not versions:
                raise RuntimeError("schema_version table is empty")
            expected_contiguous = set(range(1, max(versions) + 1))
            if versions != expected_contiguous:
                raise RuntimeError(f"schema versions are non-contiguous: {sorted(versions)}")
            current = max(versions)
            if current > supported_version:
                raise RuntimeError(
                    f"schema version {current} is newer than supported version {supported_version}"
                )
            if current < supported_version:
                raise RuntimeError(
                    f"schema version {current} is older than required version {supported_version}"
                )
            missing_tables = sorted(expected_tables - tables)
            if missing_tables:
                raise RuntimeError(f"current schema is missing tables: {', '.join(missing_tables)}")
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
            if integrity is None or integrity[0] != "ok":
                raise RuntimeError(f"integrity check failed: {integrity}")
