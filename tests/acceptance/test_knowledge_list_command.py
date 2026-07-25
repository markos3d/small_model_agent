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


def test_knowledge_list_json_matches_the_complete_fixture_inventory(tmp_path: Path) -> None:
    root = prepare_repository(tmp_path)
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))

    result = runner.invoke(
        app,
        ["knowledge", "list", str(root), "--format", "json"],
    )

    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == {
        "command": "knowledge list",
        "status": "success",
        "item_count": 3,
        "counts_by_kind": {
            "architecture_decision": 1,
            "guideline": 1,
            "rule": 1,
        },
        "counts_by_status": {"active": 2, "deprecated": 1},
        "items": expected["ordered_items"],
    }


def test_knowledge_list_is_read_only_and_lists_deprecated_knowledge(tmp_path: Path) -> None:
    root = prepare_repository(tmp_path)
    repository_files = tuple(path for path in root.rglob("*") if path.is_file())
    before = {path: path.read_bytes() for path in repository_files}

    result = runner.invoke(app, ["knowledge", "list", str(root)])

    assert result.exit_code == 0, result.stdout
    assert "stack-angular-facade (deprecated)" in result.stdout
    assert {path: path.read_bytes() for path in repository_files} == before


def test_knowledge_list_returns_exit_code_four_and_valid_json_on_content_errors(
    tmp_path: Path,
) -> None:
    root = prepare_repository(tmp_path)
    broken = root / "knowledge/company/broken.md"
    broken.write_text("No front matter.\n", encoding="utf-8")

    result = runner.invoke(
        app,
        ["knowledge", "list", str(root), "--format", "json"],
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


def test_knowledge_list_returns_exit_code_two_for_invalid_configuration(tmp_path: Path) -> None:
    root = prepare_repository(tmp_path)
    (root / ".smc/config.yaml").write_text(
        "schema_version: 1\nknowledge:\n  company: ../outside\n",
        encoding="utf-8",
    )

    result = runner.invoke(
        app,
        ["knowledge", "list", str(root), "--format", "json"],
    )

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["status"] == "failed"
    assert payload["issues"] == []
