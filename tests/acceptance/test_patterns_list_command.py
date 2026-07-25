import json
import shutil
from pathlib import Path

from typer.testing import CliRunner

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.cli.main import app

runner = CliRunner()
FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/pattern_repository"
EXPECTED_PATH = Path(__file__).parents[1] / "fixtures/expected/phase2-pattern-loading-v1.json"


def prepare_repository(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(FIXTURE_ROOT, root)
    config = root / ".smc/config.yaml"
    config.parent.mkdir()
    config.write_text(YamlConfigLoader().render_default(), encoding="utf-8")
    return root


def test_patterns_list_json_matches_the_complete_fixture_inventory(tmp_path: Path) -> None:
    root = prepare_repository(tmp_path)
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))

    result = runner.invoke(
        app,
        ["patterns", "list", str(root), "--format", "json"],
    )

    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == {
        "command": "patterns list",
        "status": "success",
        "pattern_count": 2,
        "counts_by_status": {"approved": 1, "deprecated": 1},
        "patterns": expected["ordered_patterns"],
    }


def test_patterns_list_is_read_only_and_lists_deprecated_patterns(tmp_path: Path) -> None:
    root = prepare_repository(tmp_path)
    pattern_files = tuple(path for path in root.rglob("*") if path.is_file())
    before = {path: path.read_bytes() for path in pattern_files}

    result = runner.invoke(app, ["patterns", "list", str(root)])

    assert result.exit_code == 0, result.stdout
    assert "spring-rest-endpoint-v1 (deprecated)" in result.stdout
    assert {path: path.read_bytes() for path in pattern_files} == before


def test_patterns_list_returns_exit_code_four_and_valid_json_on_content_errors(
    tmp_path: Path,
) -> None:
    root = prepare_repository(tmp_path)
    broken = root / "patterns/angular/broken/pattern.yaml"
    broken.parent.mkdir()
    broken.write_text("id: [\n", encoding="utf-8")

    result = runner.invoke(
        app,
        ["patterns", "list", str(root), "--format", "json"],
    )

    assert result.exit_code == 4
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["issues"][0]["code"] == "malformed_pattern_yaml"
    assert payload["issues"][0]["path"] == "patterns/angular/broken/pattern.yaml"


def test_patterns_list_returns_exit_code_two_for_invalid_configuration(tmp_path: Path) -> None:
    root = prepare_repository(tmp_path)
    (root / ".smc/config.yaml").write_text(
        "schema_version: 1\npatterns: ../outside\n",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["patterns", "list", str(root), "--format", "json"],
    )

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["issues"] == []
