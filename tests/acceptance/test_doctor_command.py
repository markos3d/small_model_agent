import gc
import json
import logging
import shutil
import sqlite3
from pathlib import Path

import pytest
from ruamel.yaml import YAML
from typer.testing import CliRunner

from smc.adapters.diagnostics.local_environment import LocalEnvironmentProbe
from smc.cli.main import app

runner = CliRunner()
FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/angular_spring_repository"
EXPECTED_ORDER = [
    "python-runtime",
    "project-path",
    "configuration-file",
    "configuration-schema",
    "resolved-paths",
    "configured-repository-root",
    "runtime-directory",
    "sqlite-path",
    "benchmark-traces-path",
    "sqlite-runtime",
    "sqlite-initialization",
    "sqlite-schema",
    "benchmark-traces-initialization",
    "benchmark-traces-schema",
    "repository-traversal",
    "configured-stacks",
    "llm-configuration",
    "embeddings-configuration",
    "reranker-configuration",
    "mcp-configuration",
    "execution-configuration",
    "deferred-providers",
]


def test_doctor_help_is_available() -> None:
    result = runner.invoke(app, ["doctor", "--help"])

    assert result.exit_code == 0
    assert "smc doctor" in result.stdout.lower()
    assert "--format" in result.stdout


def test_doctor_passes_after_initialization(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])
    assert initialized.exit_code == 0

    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload["healthy"]
    assert [check["name"] for check in payload["checks"]] == EXPECTED_ORDER
    provider_check = next(
        check for check in payload["checks"] if check["name"] == "deferred-providers"
    )
    assert provider_check["status"] == "not_configured"
    assert all(
        check["status"] != "failed" or check["corrective_action"] for check in payload["checks"]
    )


def test_doctor_human_output_is_concise(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0

    result = runner.invoke(app, ["doctor", str(tmp_path)])

    assert result.exit_code == 0
    assert "SMC doctor: healthy" in result.stdout
    assert "python-runtime: passed" in result.stdout
    assert "deferred-providers: not_configured" in result.stdout


@pytest.mark.parametrize(
    ("retrieval", "providers", "enabled", "commands", "provider_status", "execution_status"),
    [
        ("hybrid", False, False, False, "not_configured", "not_configured"),
        ("hybrid", True, False, False, "passed", "not_configured"),
        ("lexical", True, False, False, "warning", "not_configured"),
        ("hybrid", False, True, False, "not_configured", "warning"),
        ("hybrid", True, True, True, "passed", "passed"),
    ],
)
def test_doctor_reports_effective_runtime_configuration_without_network_or_execution(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    retrieval: str,
    providers: bool,
    enabled: bool,
    commands: bool,
    provider_status: str,
    execution_status: str,
) -> None:
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0
    config_path = tmp_path / ".smc/config.yaml"
    yaml = YAML()
    config = yaml.load(config_path.read_text(encoding="utf-8"))
    endpoint = {
        "base_url": "http://127.0.0.1:9",
        "served_model_id": "private-model-identifier",
        "request_timeout_ms": 1000,
    }
    config["benchmark"]["runner"] = endpoint
    config["planning"] = {
        "retrieval": retrieval,
        "embeddings": endpoint if providers else None,
        "reranker": endpoint if providers else None,
        "mcp_read_tools": [
            {
                "local_name": "mcp_search",
                "remote_name": "private-tool-name",
                "endpoint": "http://127.0.0.1:9/private-endpoint",
                "read_only": True,
            }
        ]
        if providers
        else [],
    }
    config["execution"] = {
        "enabled": enabled,
        "test_commands": {"unit": ["must-not-execute", "private-argument"]} if commands else {},
    }
    with config_path.open("w", encoding="utf-8") as stream:
        yaml.dump(config, stream)

    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("Offline doctor must not contact services or run verification commands")

    monkeypatch.setattr("socket.create_connection", forbidden)
    monkeypatch.setattr("subprocess.Popen", forbidden)
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    checks = {check["name"]: check for check in payload["checks"]}
    assert checks["llm-configuration"]["status"] == "passed"
    assert "not checked" in checks["llm-configuration"]["message"]
    assert checks["embeddings-configuration"]["status"] == provider_status
    assert checks["reranker-configuration"]["status"] == provider_status
    assert checks["execution-configuration"]["status"] == execution_status
    assert checks["mcp-configuration"]["status"] == ("passed" if providers else "not_configured")
    for check in checks.values():
        if check["status"] == "warning" and check["name"] != "configured-stacks":
            assert check["corrective_action"]
    assert "127.0.0.1" not in result.stdout
    assert "private-" not in result.stdout
    assert "must-not-execute" not in result.stdout
    assert before == {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    human = runner.invoke(app, ["doctor", str(tmp_path)])
    assert human.exit_code == 0, human.stdout
    if execution_status == "warning":
        assert "execution.test_commands" in human.stdout
    if provider_status == "warning":
        assert "planning.retrieval to hybrid" in human.stdout


def test_doctor_has_actionable_failure_before_initialization(tmp_path: Path) -> None:
    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    failures = [check for check in payload["checks"] if check["status"] == "failed"]
    assert failures
    assert all(check["corrective_action"] for check in failures)


def test_doctor_returns_configuration_exit_code_for_invalid_config(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])
    assert initialized.exit_code == 0
    (tmp_path / ".smc/config.yaml").write_text("unexpected: true\n", encoding="utf-8")

    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    config_check = next(
        check for check in payload["checks"] if check["name"] == "configuration-schema"
    )
    assert config_check["status"] == "failed"
    assert config_check["corrective_action"]
    assert not any(check["name"] == "llm-configuration" for check in payload["checks"])


def test_malformed_configuration_uses_invalid_configuration_exit_code(
    tmp_path: Path,
) -> None:
    (tmp_path / ".smc").mkdir()
    (tmp_path / ".smc/config.yaml").write_text("project: [\n", encoding="utf-8")

    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert not payload["healthy"]
    assert "Traceback" not in result.stdout


def test_invalid_configured_repository_root_is_a_required_capability_failure(
    tmp_path: Path,
) -> None:
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0
    config = tmp_path / ".smc/config.yaml"
    config.write_text(
        config.read_text(encoding="utf-8").replace("root: .", "root: missing-repository"),
        encoding="utf-8",
    )

    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    failure = next(
        check for check in payload["checks"] if check["name"] == "configured-repository-root"
    )
    assert failure["status"] == "failed"
    assert failure["corrective_action"]


def test_unreadable_configuration_is_invalid_where_testable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0
    from smc.adapters.configuration import diagnostics as configuration_diagnostics

    original_access = configuration_diagnostics.os.access

    def access(path: object, mode: int) -> bool:
        if Path(path) == tmp_path / ".smc/config.yaml":
            return False
        return original_access(path, mode)

    monkeypatch.setattr(configuration_diagnostics.os, "access", access)
    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    failure = next(check for check in payload["checks"] if check["name"] == "configuration-file")
    assert failure["status"] == "failed"


def test_unwritable_runtime_and_sqlite_parent_fail_where_testable(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0
    from smc.adapters.diagnostics import local_environment

    original_access = local_environment.os.access

    def access(path: object, mode: int) -> bool:
        if Path(path) == tmp_path / ".smc" and mode == local_environment.os.W_OK:
            return False
        return original_access(path, mode)

    monkeypatch.setattr(local_environment.os, "access", access)
    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    failed_names = {check["name"] for check in payload["checks"] if check["status"] == "failed"}
    assert {"runtime-directory", "sqlite-path", "benchmark-traces-path"} <= failed_names


def test_missing_configured_sqlite_parent_and_database_fail(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0
    config = tmp_path / ".smc/config.yaml"
    config.write_text(
        config.read_text(encoding="utf-8").replace("path: .smc/smc.db", "path: unavailable/smc.db"),
        encoding="utf-8",
    )

    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    statuses = {check["name"]: check["status"] for check in payload["checks"]}
    assert statuses["sqlite-path"] == "failed"
    assert statuses["sqlite-schema"] == "failed"


def test_missing_benchmark_trace_database_fails_doctor(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0
    gc.collect()
    (tmp_path / ".smc/benchmark-traces.db").unlink()

    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 1
    payload = json.loads(result.stdout)
    statuses = {check["name"]: check["status"] for check in payload["checks"]}
    assert statuses["benchmark-traces-path"] == "passed"
    assert statuses["benchmark-traces-schema"] == "failed"
    failure = next(
        check for check in payload["checks"] if check["name"] == "benchmark-traces-schema"
    )
    assert "smc init" in failure["corrective_action"]


def test_logs_do_not_corrupt_doctor_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert runner.invoke(app, ["init", str(tmp_path)]).exit_code == 0
    original = LocalEnvironmentProbe.inspect

    def inspect_with_log(
        self: LocalEnvironmentProbe,
        root: Path,
        configuration: object,
    ) -> object:
        logging.getLogger("smc.test").warning("doctor diagnostic on stderr")
        return original(self, root, configuration)  # type: ignore[arg-type]

    monkeypatch.setattr(LocalEnvironmentProbe, "inspect", inspect_with_log)
    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 0
    assert json.loads(result.stdout)["healthy"]


def test_tracebacks_are_hidden_unless_debug_is_enabled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class BrokenDiagnostics:
        def execute(self, root: Path) -> object:
            del root
            raise RuntimeError("forced diagnostic failure")

    monkeypatch.setattr(
        "smc.cli.main.build_diagnose_project",
        lambda: BrokenDiagnostics(),
    )
    normal = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])
    debug = runner.invoke(
        app,
        ["--debug", "doctor", str(tmp_path), "--format", "json"],
    )

    assert normal.exit_code == 1
    assert "Traceback" not in normal.stdout
    assert json.loads(normal.stdout)["error"] == "forced diagnostic failure"
    assert isinstance(debug.exception, RuntimeError)


def test_doctor_does_not_modify_repository_analysis_state(tmp_path: Path) -> None:
    root = tmp_path / "repository"
    shutil.copytree(FIXTURE_ROOT, root)
    assert runner.invoke(app, ["init", str(root)]).exit_code == 0
    analyzed = runner.invoke(app, ["analyze", str(root), "--format", "json"])
    assert analyzed.exit_code == 0, analyzed.stdout
    before_files = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }
    database = root / ".smc/smc.db"
    with sqlite3.connect(database) as connection:
        before_counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("scans", "fingerprints", "artifacts", "relationships")
        }

    result = runner.invoke(app, ["doctor", str(root), "--format", "json"])

    assert result.exit_code == 0, result.stdout
    after_files = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }
    assert after_files == before_files
    with sqlite3.connect(database) as connection:
        after_counts = {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in ("scans", "fingerprints", "artifacts", "relationships")
        }
    assert after_counts == before_counts
