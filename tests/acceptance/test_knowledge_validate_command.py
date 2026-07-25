import json
import shutil
from pathlib import Path

from typer.testing import CliRunner

from smc.adapters.configuration.yaml_loader import YamlConfigLoader
from smc.cli.main import app

runner = CliRunner()
FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/knowledge_repository"
EXPECTED_PATH = Path(__file__).parents[1] / "fixtures/expected/phase2-knowledge-loading-v1.json"


def prepare_repository(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(FIXTURE_ROOT, root)
    config = root / ".smc/config.yaml"
    config.parent.mkdir()
    config.write_text(YamlConfigLoader().render_default(), encoding="utf-8")
    return root


def test_knowledge_validate_json_matches_the_fixture_contract(tmp_path: Path) -> None:
    root = prepare_repository(tmp_path)
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))

    result = runner.invoke(
        app,
        ["knowledge", "validate", str(root), "--format", "json"],
    )

    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    assert payload["status"] == "valid"
    assert payload["item_count"] == 3
    assert payload["counts_by_kind"] == {
        "architecture_decision": 1,
        "guideline": 1,
        "rule": 1,
    }
    assert payload["counts_by_status"] == {"active": 2, "deprecated": 1}
    assert payload["items"] == expected["ordered_items"]


def test_knowledge_validate_returns_exit_code_four_and_valid_json_on_errors(
    tmp_path: Path,
) -> None:
    root = prepare_repository(tmp_path)
    broken = root / "knowledge/company/broken.md"
    broken.write_text("No front matter.\n", encoding="utf-8")

    result = runner.invoke(
        app,
        ["knowledge", "validate", str(root), "--format", "json"],
    )

    assert result.exit_code == 4
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["issues"] == [
        {
            "code": "missing_front_matter",
            "message": "document must begin with a YAML front matter delimiter ('---')",
            "path": "knowledge/company/broken.md",
        }
    ]
