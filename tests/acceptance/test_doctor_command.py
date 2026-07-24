import json
from pathlib import Path

from typer.testing import CliRunner

from smc.cli.main import app

runner = CliRunner()


def test_doctor_passes_after_initialization(tmp_path: Path) -> None:
    initialized = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])
    assert initialized.exit_code == 0

    result = runner.invoke(app, ["doctor", str(tmp_path), "--format", "json"])

    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload["healthy"]
    provider_check = next(
        check for check in payload["checks"] if check["name"] == "later-providers"
    )
    assert provider_check["status"] == "not_configured"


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
    config_check = next(check for check in payload["checks"] if check["name"] == "configuration")
    assert config_check["status"] == "failed"
    assert config_check["corrective_action"]
