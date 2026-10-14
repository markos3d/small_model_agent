import json
import logging
import shutil
from pathlib import Path

import pytest
from typer.testing import CliRunner

from smc.adapters.parsers.typescript_parser import TypeScriptAngularParser
from smc.adapters.persistence.sqlite_artifact_index import SQLiteArtifactIndex
from smc.cli.main import app
from smc.domain.policies import production_pattern_eligibility

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/angular_spring_repository"
EXPECTED_ACCEPTANCE = Path(__file__).parents[1] / "fixtures/expected/phase1-acceptance-v1.json"
MANIFEST_NAMES = {
    "repository.json",
    "artifacts.jsonl",
    "graph.json",
    "scan-report.json",
    "fingerprints.json",
}
runner = CliRunner()


def _initialized_fixture(tmp_path: Path) -> Path:
    root = tmp_path / "repository"
    shutil.copytree(FIXTURE_ROOT, root)
    initialized = runner.invoke(app, ["init", str(root), "--format", "json"])
    assert initialized.exit_code == 0, initialized.stdout
    return root


def _analyze_json(root: Path) -> dict[str, object]:
    result = runner.invoke(app, ["analyze", str(root), "--format", "json"])
    assert result.exit_code == 0, result.stdout
    return json.loads(result.stdout)


def _artifact_records(root: Path) -> list[dict[str, object]]:
    return [
        json.loads(line)
        for line in (root / ".smc/artifacts.jsonl").read_text(encoding="utf-8").splitlines()
        if json.loads(line)["record_type"] == "artifact"
    ]


def _source_bytes(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and ".smc" not in path.relative_to(root).parts
    }


def _stable_manifest_content(root: Path) -> dict[str, object]:
    def without_attempt_metadata(value: object) -> object:
        if isinstance(value, list):
            return [without_attempt_metadata(item) for item in value]
        if not isinstance(value, dict):
            return value
        return {
            key: without_attempt_metadata(item)
            for key, item in value.items()
            if key not in {"scan_id", "id", "started_at", "completed_at"}
        }

    result: dict[str, object] = {}
    for name in MANIFEST_NAMES:
        path = root / ".smc" / name
        if name == "artifacts.jsonl":
            value = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        else:
            value = json.loads(path.read_text(encoding="utf-8"))
        result[name] = without_attempt_metadata(value)
    return result


def test_analyze_help_is_available() -> None:
    result = runner.invoke(app, ["analyze", "--help"])

    assert result.exit_code == 0
    assert "smc analyze" in result.stdout.lower()
    assert "--format" in result.stdout


@pytest.mark.parametrize("second_module", ["./../model/item.model", "../model/item.model"])
def test_analysis_merges_imports_to_the_same_file(tmp_path: Path, second_module: str) -> None:
    root = tmp_path / "repository"
    (root / "src/store").mkdir(parents=True)
    (root / "src/model").mkdir()
    (root / "src/model/item.model.ts").write_text(
        "export interface Item {}\nexport interface ItemFilter {}\n", encoding="utf-8"
    )
    (root / "src/store/item.actions.ts").write_text(
        "import { Item } from '../model/item.model';\n"
        f"import {{ ItemFilter }} from '{second_module}';\n",
        encoding="utf-8",
    )
    assert runner.invoke(app, ["init", str(root)]).exit_code == 0

    # The full scan and the cached scan must both persist one logical graph edge.
    source_before = _source_bytes(root)
    first_graph = None
    for _ in range(2):
        payload = _analyze_json(root)
        graph = json.loads((root / ".smc/graph.json").read_text(encoding="utf-8"))
        imports = [edge for edge in graph["relationships"] if edge["kind"] == "imports"]
        assert len(imports) == 1
        assert "../model/item.model" in imports[0]["reason"]
        assert second_module in imports[0]["reason"]
        if first_graph is not None:
            assert payload["fingerprint_counts"] == {"unchanged": 2}
        index = SQLiteArtifactIndex(root / ".smc/smc.db")
        results = index.load_latest_completed_parse_results(str(payload["repository_id"]))
        actions = next(item for item in results if item.path == "src/store/item.actions.ts")
        assert {item.module for item in actions.imports} == {"../model/item.model", second_module}
        assert {binding.imported_name for item in actions.imports for binding in item.bindings} == {
            "Item",
            "ItemFilter",
        }
        if first_graph is None:
            first_graph = imports
        else:
            assert imports == first_graph
    assert _source_bytes(root) == source_before


def test_fixture_analysis_json_and_manifests_are_consistent(tmp_path: Path) -> None:
    root = _initialized_fixture(tmp_path)
    payload = _analyze_json(root)

    assert payload["command"] == "analyze"
    assert payload["scan_status"] == "completed"
    assert payload["detected_stacks"] == ["angular", "spring", "postgresql"]
    assert payload["parser_warning_count"] > 0
    assert payload["skipped_source_count"] > 0
    assert {Path(path).name for path in payload["exported_manifest_paths"]} == MANIFEST_NAMES
    assert {path.name for path in (root / ".smc").iterdir()} >= MANIFEST_NAMES

    repository = json.loads((root / ".smc/repository.json").read_text(encoding="utf-8"))
    graph = json.loads((root / ".smc/graph.json").read_text(encoding="utf-8"))
    report = json.loads((root / ".smc/scan-report.json").read_text(encoding="utf-8"))
    fingerprints = json.loads((root / ".smc/fingerprints.json").read_text(encoding="utf-8"))[
        "fingerprints"
    ]
    artifacts = _artifact_records(root)
    artifact_ids = {record["artifact_id"] for record in artifacts}
    artifact_paths = {record["path"] for record in artifacts}
    assert repository["repository_id"] == payload["repository_id"]
    assert repository["scan_id"] == payload["scan_id"]
    assert [item["stack"] for item in report["stacks"]] == [
        "angular",
        "postgresql",
        "spring",
    ]
    assert report["parser_warnings"]
    assert report["skipped_sources"]
    assert {item["path"] for item in fingerprints} <= artifact_paths
    assert all(
        edge["source_artifact_id"] in artifact_ids and edge["target_artifact_id"] in artifact_ids
        for edge in graph["relationships"]
    )
    assert all(
        record["classification"]["reasons"]
        and record["classification"]["role"]
        and record["classification"]["quality"]
        and record["classification"]["confidence"] > 0
        for record in artifacts
    )
    absolute_root = str(root.resolve())
    assert all(
        absolute_root not in (root / ".smc" / name).read_text(encoding="utf-8")
        for name in MANIFEST_NAMES
    )

    index = SQLiteArtifactIndex(root / ".smc/smc.db")
    persisted = index.load_completed_scan(str(payload["repository_id"]), str(payload["scan_id"]))
    assert persisted is not None
    assert {artifact.id for artifact in persisted.artifacts} == artifact_ids
    unsafe_roles = {"test", "mock", "demo", "storybook", "generated", "unknown"}
    unsafe_qualities = {"discouraged", "forbidden", "unknown"}
    for artifact in persisted.artifacts:
        if (
            artifact.classification.role.value in unsafe_roles
            or artifact.classification.quality.value in unsafe_qualities
        ):
            assert not production_pattern_eligibility(artifact).eligible


def test_human_output_is_concise_and_keeps_partial_warnings_visible(tmp_path: Path) -> None:
    root = _initialized_fixture(tmp_path)
    result = runner.invoke(app, ["analyze", str(root)])

    assert result.exit_code == 0
    assert "Analyzed repository" in result.stdout
    assert "Stacks: angular, spring, postgresql" in result.stdout
    assert "Warning " in result.stdout
    assert "Skipped " in result.stdout
    assert str(root.resolve()) not in result.stdout


def test_logs_do_not_corrupt_json_stdout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = _initialized_fixture(tmp_path)
    original = TypeScriptAngularParser.parse

    def parse_with_log(self: TypeScriptAngularParser, document: object) -> object:
        logging.getLogger("smc.test").warning("parser diagnostic on stderr")
        return original(self, document)  # type: ignore[arg-type]

    monkeypatch.setattr(TypeScriptAngularParser, "parse", parse_with_log)
    result = runner.invoke(app, ["analyze", str(root), "--format", "json"])

    assert result.exit_code == 0
    assert json.loads(result.stdout)["scan_status"] == "completed"


def test_incremental_reuse_changes_deletions_and_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _initialized_fixture(tmp_path)
    parse_count = 0
    original = TypeScriptAngularParser.parse

    def counting_parse(self: TypeScriptAngularParser, document: object) -> object:
        nonlocal parse_count
        parse_count += 1
        return original(self, document)  # type: ignore[arg-type]

    monkeypatch.setattr(TypeScriptAngularParser, "parse", counting_parse)
    first = _analyze_json(root)
    assert parse_count > 0
    initial_artifacts = {
        record["path"]: record["artifact_id"] for record in _artifact_records(root)
    }

    parse_count = 0
    unchanged = _analyze_json(root)
    assert unchanged["fingerprint_counts"] == {"unchanged": unchanged["fingerprint_count"]}
    assert parse_count == 0
    assert _artifact_records(root)

    changed_path = root / "src/app/customer/customer-table.component.ts"
    changed_path.write_text(
        changed_path.read_text(encoding="utf-8") + "\n// content-only change\n",
        encoding="utf-8",
    )
    changed = _analyze_json(root)
    assert changed["fingerprint_counts"]["changed"] == 1
    assert parse_count == 1
    changed_artifacts = {
        record["path"]: record["artifact_id"] for record in _artifact_records(root)
    }
    assert (
        changed_artifacts[changed_path.relative_to(root).as_posix()]
        == initial_artifacts[changed_path.relative_to(root).as_posix()]
    )

    deleted_path = root / "src/app/customer/customer-table.component.scss"
    deleted_path.unlink()
    deleted = _analyze_json(root)
    assert deleted["fingerprint_counts"]["deleted"] == 1
    current_paths = {record["path"] for record in _artifact_records(root)}
    assert deleted_path.relative_to(root).as_posix() not in current_paths
    fingerprints = json.loads((root / ".smc/fingerprints.json").read_text(encoding="utf-8"))[
        "fingerprints"
    ]
    assert deleted_path.relative_to(root).as_posix() not in {item["path"] for item in fingerprints}

    index = SQLiteArtifactIndex(root / ".smc/smc.db")
    history = index.load_completed_scan_history(str(first["repository_id"]))
    assert len(history) == 4
    assert index.load_completed_scan(str(first["repository_id"]), str(first["scan_id"])) is not None


def test_phase_one_fixture_contract_is_reproducible_and_source_read_only(tmp_path: Path) -> None:
    root = _initialized_fixture(tmp_path)
    expected = json.loads(EXPECTED_ACCEPTANCE.read_text(encoding="utf-8"))
    source_before = _source_bytes(root)

    first = _analyze_json(root)
    first_content = _stable_manifest_content(root)
    artifacts = _artifact_records(root)
    by_id = {str(record["artifact_id"]): record for record in artifacts}
    artifacts_by_path: dict[str, list[dict[str, object]]] = {}
    for record in artifacts:
        artifacts_by_path.setdefault(str(record["path"]), []).append(record)
    index = SQLiteArtifactIndex(root / ".smc/smc.db")
    persisted = index.load_completed_scan(str(first["repository_id"]), str(first["scan_id"]))
    assert persisted is not None
    persisted_by_id = {artifact.id: artifact for artifact in persisted.artifacts}

    for item in expected["artifacts"]:
        matching = artifacts_by_path[item["path"]]
        assert matching
        for record in matching:
            classification = record["classification"]
            assert isinstance(classification, dict)
            assert classification["role"] == item["role"]
            assert classification["quality"] == item["quality"]
            assert classification["confidence"] > 0
            assert classification["reasons"]
            artifact = persisted_by_id[str(record["artifact_id"])]
            assert production_pattern_eligibility(artifact).eligible is item["eligible"]

    graph = json.loads((root / ".smc/graph.json").read_text(encoding="utf-8"))
    actual_relationships = {
        (
            by_id[relationship["source_artifact_id"]]["path"],
            by_id[relationship["source_artifact_id"]]["artifact_type"],
            relationship["kind"],
            by_id[relationship["target_artifact_id"]]["path"],
            by_id[relationship["target_artifact_id"]]["artifact_type"],
        )
        for relationship in graph["relationships"]
    }
    assert {
        (
            item["source_path"],
            item["source_type"],
            item["kind"],
            item["target_path"],
            item["target_type"],
        )
        for item in expected["relationships"]
    } <= actual_relationships

    report = json.loads((root / ".smc/scan-report.json").read_text(encoding="utf-8"))
    assert [
        {"path": item["path"], "code": item["code"]} for item in report["parser_warnings"]
    ] == expected["parser_warnings"]

    second = _analyze_json(root)
    assert second["fingerprint_counts"] == {"unchanged": second["fingerprint_count"]}
    assert _stable_manifest_content(root) == first_content
    assert _source_bytes(root) == source_before

    history = index.load_completed_scan_history(str(first["repository_id"]))
    assert [scan.id for scan in history] == [first["scan_id"], second["scan_id"]]
    assert all(scan.status.value == "completed" for scan in history)
    assert index.load_completed_scan(str(first["repository_id"]), str(first["scan_id"])) is not None


def test_empty_repository_analysis_succeeds(tmp_path: Path) -> None:
    root = tmp_path / "empty"
    initialized = runner.invoke(app, ["init", str(root), "--format", "json"])
    assert initialized.exit_code == 0

    payload = _analyze_json(root)

    assert payload["artifact_count"] == 0
    assert payload["relationship_count"] == 0
    assert payload["fingerprint_count"] == 0
    assert {path.name for path in (root / ".smc").iterdir()} >= MANIFEST_NAMES
    records = (root / ".smc/artifacts.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(records) == 1
    assert json.loads(records[0])["record_type"] == "manifest"


def test_configuration_failure_uses_existing_error_contract(tmp_path: Path) -> None:
    root = tmp_path / "not-initialized"
    root.mkdir()

    result = runner.invoke(app, ["analyze", str(root), "--format", "json"])

    assert result.exit_code == 2
    payload = json.loads(result.stdout)
    assert payload["command"] == "analyze"
    assert payload["status"] == "failed"
    assert "Traceback" not in result.stdout
