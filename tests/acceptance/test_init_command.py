import json
from pathlib import Path

from typer.testing import CliRunner

from smc.cli.main import app

runner = CliRunner()


def test_help_is_available() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    assert "Small Model Coding Runtime" in result.stdout


def test_init_is_idempotent_and_json_is_machine_readable(tmp_path: Path) -> None:
    first = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])
    second = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])

    assert first.exit_code == 0, first.stdout
    assert second.exit_code == 0, second.stdout
    first_payload = json.loads(first.stdout)
    second_payload = json.loads(second.stdout)
    assert ".smc/config.yaml" in first_payload["created"]
    assert ".smc/config.yaml" in second_payload["existing"]
    assert (tmp_path / ".smc/smc.db").is_file()
    assert (tmp_path / "knowledge").is_dir()
    assert (tmp_path / "patterns").is_dir()


def test_init_does_not_overwrite_existing_configuration(tmp_path: Path) -> None:
    config = tmp_path / ".smc/config.yaml"
    config.parent.mkdir()
    config.write_text("user-owned: true\n", encoding="utf-8")

    result = runner.invoke(app, ["init", str(tmp_path), "--format", "json"])

    assert result.exit_code == 0
    assert config.read_text(encoding="utf-8") == "user-owned: true\n"
