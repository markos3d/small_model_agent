import json
import shutil
import subprocess
from pathlib import Path

from typer.testing import CliRunner

from smc.cli.main import app

runner = CliRunner()
FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/angular_spring_repository"
EXPECTED_PATH = Path(__file__).parents[1] / "fixtures/expected/phase2-pattern-proposal-v1.json"
SOURCE_PATH = "src/app/customer/customer-table.component.ts"


def git(root: Path, *arguments: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), *arguments],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def prepare_repository(tmp_path: Path, *, analyze: bool = True) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(FIXTURE_ROOT, root)
    (root / ".gitignore").write_text(".smc/\n", encoding="utf-8")
    git(root, "init", "--quiet")
    git(root, "config", "user.name", "SMC Tests")
    git(root, "config", "user.email", "smc-tests@example.invalid")
    git(root, "add", ".")
    git(root, "commit", "--quiet", "-m", "fixture")
    initialized = runner.invoke(app, ["init", str(root), "--format", "json"])
    assert initialized.exit_code == 0, initialized.stdout
    if analyze:
        analyzed = runner.invoke(app, ["analyze", str(root), "--format", "json"])
        assert analyzed.exit_code == 0, analyzed.stdout
    return root


def proposal_arguments(root: Path, source: str = SOURCE_PATH) -> list[str]:
    return [
        "patterns",
        "propose",
        source,
        "--project",
        str(root),
        "--id",
        "angular-customer-table-v1",
        "--name",
        "Angular customer table",
        "--stack",
        "angular=>=17",
        "--intent",
        "create_table",
        "--constraint",
        "use_facade",
        "--allow-copy",
        "structure",
        "--format",
        "json",
    ]


def test_patterns_propose_json_matches_versioned_preview_and_is_read_only(
    tmp_path: Path,
) -> None:
    root = prepare_repository(tmp_path)
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
    before = {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }

    result = runner.invoke(app, proposal_arguments(root))

    assert result.exit_code == 0, result.stdout
    payload = json.loads(result.stdout)
    stable = dict(payload)
    stable.pop("scan_id")
    stable.pop("metadata_yaml")
    stable["proposal"] = dict(stable["proposal"])
    stable["proposal"]["source"] = dict(stable["proposal"]["source"])
    commit = stable["proposal"]["source"].pop("commit")
    assert len(commit) == 40
    assert stable == expected["payload_without_runtime_identity"]
    assert "status: candidate" in payload["metadata_yaml"]
    assert not (root / "patterns/angular/angular-customer-table-v1").exists()
    assert {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    } == before


def test_patterns_propose_human_output_is_an_explicit_preview(tmp_path: Path) -> None:
    root = prepare_repository(tmp_path)
    arguments = proposal_arguments(root)
    arguments[-2:] = []

    result = runner.invoke(app, arguments)

    assert result.exit_code == 0, result.stdout
    assert "Pattern proposal preview (no files written)" in result.stdout
    assert "pattern.yaml:" in result.stdout
    assert "status: candidate" in result.stdout


def test_patterns_propose_rejects_ineligible_source_with_exit_code_four(
    tmp_path: Path,
) -> None:
    root = prepare_repository(tmp_path)

    result = runner.invoke(
        app,
        proposal_arguments(root, "src/app/customer/customer-table.component.spec.ts"),
    )

    assert result.exit_code == 4
    payload = json.loads(result.stdout)
    assert payload["issues"][0]["code"] == "ineligible_pattern_source"
    assert "role 'test'" in payload["issues"][0]["message"]


def test_patterns_propose_requires_completed_scan_with_exit_code_three(
    tmp_path: Path,
) -> None:
    root = prepare_repository(tmp_path, analyze=False)

    result = runner.invoke(app, proposal_arguments(root))

    assert result.exit_code == 3
    payload = json.loads(result.stdout)
    assert payload["code"] == "missing_completed_scan"


def test_patterns_propose_rejects_dirty_worktree_with_exit_code_three(
    tmp_path: Path,
) -> None:
    root = prepare_repository(tmp_path)
    source = root / SOURCE_PATH
    source.write_text(source.read_text(encoding="utf-8") + "\n// dirty\n", encoding="utf-8")

    result = runner.invoke(app, proposal_arguments(root))

    assert result.exit_code == 3
    payload = json.loads(result.stdout)
    assert payload["code"] == "dirty_working_tree"


def test_patterns_propose_invalid_stack_option_returns_json_exit_code_two(
    tmp_path: Path,
) -> None:
    root = prepare_repository(tmp_path)
    arguments = proposal_arguments(root)
    arguments[arguments.index("angular=>=17")] = "angular"

    result = runner.invoke(app, arguments)

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["code"] == "invalid_stack_option"


def test_patterns_propose_help_documents_required_preview_inputs() -> None:
    result = runner.invoke(app, ["patterns", "propose", "--help"])

    assert result.exit_code == 0
    assert "--project" in result.stdout
    assert "--allow-copy" in result.stdout
    assert "--prohibit-copy" in result.stdout
