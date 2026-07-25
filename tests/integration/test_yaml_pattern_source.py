import json
from pathlib import Path

import pytest

from smc.adapters.patterns.yaml_source import YamlPatternSource
from smc.domain.errors import PatternValidationError

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/pattern_repository"
EXPECTED_PATH = Path(__file__).parents[1] / "fixtures/expected/phase2-pattern-loading-v1.json"


def source(root: Path) -> YamlPatternSource:
    return YamlPatternSource(root, root / "patterns")


def render_pattern(pattern: object) -> dict[str, object]:
    return {
        "id": pattern.id,
        "metadata_path": pattern.metadata_path,
        "name": pattern.name,
        "quality": pattern.quality.value,
        "source_paths": list(pattern.source_paths),
        "status": pattern.status.value,
    }


def write_pattern(path: Path, identifier: str, *, extra: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"id: {identifier}\n"
        "name: Valid pattern\n"
        "status: approved\n"
        "quality: production\n"
        "intents:\n"
        "  - create_feature\n"
        "stack:\n"
        '  angular: ">=17"\n'
        "source:\n"
        "  repository: customer-portal\n"
        "  commit: abc123\n"
        "allowed_copy:\n"
        "  - structure\n"
        "prohibited_copy:\n"
        "  - identifiers\n"
        "  - mock_data\n"
        "constraints:\n"
        "  - use_facade\n"
        f"{extra}",
        encoding="utf-8",
    )


def test_fixture_loads_in_versioned_deterministic_order_without_modification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
    fixture_paths = tuple(path for path in FIXTURE_ROOT.rglob("*") if path.is_file())
    before = {path: path.read_bytes() for path in fixture_paths}
    original_rglob = Path.rglob

    first = source(FIXTURE_ROOT).load()

    def reversed_rglob(path: Path, pattern: str) -> object:
        return iter(reversed(tuple(original_rglob(path, pattern))))

    monkeypatch.setattr(Path, "rglob", reversed_rglob)
    second = source(FIXTURE_ROOT).load()

    assert [render_pattern(pattern) for pattern in first] == expected["ordered_patterns"]
    assert second == first
    assert {path: path.read_bytes() for path in fixture_paths} == before


def test_only_exact_pattern_yaml_files_are_discovered(tmp_path: Path) -> None:
    (tmp_path / "patterns/example").mkdir(parents=True)
    (tmp_path / "patterns/example/Pattern.yaml").write_text("invalid: true\n", encoding="utf-8")
    (tmp_path / "patterns/example/metadata.yaml").write_text("invalid: true\n", encoding="utf-8")

    assert source(tmp_path).load() == ()


def test_documented_layout_and_library_stack_are_validated(tmp_path: Path) -> None:
    write_pattern(tmp_path / "patterns/too-shallow/pattern.yaml", "shallow")
    mismatched = tmp_path / "patterns/spring/mismatched/pattern.yaml"
    write_pattern(mismatched, "mismatched")

    with pytest.raises(PatternValidationError) as captured:
        source(tmp_path).load()

    assert [(issue.path, issue.code) for issue in captured.value.issues] == [
        ("patterns/spring/mismatched/pattern.yaml", "invalid_pattern"),
        ("patterns/too-shallow/pattern.yaml", "invalid_pattern_layout"),
    ]
    assert "library stack 'spring'" in captured.value.issues[0].message


def test_duplicate_identifiers_are_reported_for_every_metadata_path_in_stable_order(
    tmp_path: Path,
) -> None:
    write_pattern(tmp_path / "patterns/angular/z/pattern.yaml", "duplicate-id")
    write_pattern(tmp_path / "patterns/angular/a/pattern.yaml", "duplicate-id")

    with pytest.raises(PatternValidationError) as captured:
        source(tmp_path).load()

    issues = captured.value.issues
    assert [issue.path for issue in issues] == [
        "patterns/angular/a/pattern.yaml",
        "patterns/angular/z/pattern.yaml",
    ]
    assert {issue.code for issue in issues} == {"duplicate_pattern_identifier"}
    assert all(
        "patterns/angular/a/pattern.yaml, patterns/angular/z/pattern.yaml" in issue.message
        for issue in issues
    )


def test_malformed_unknown_and_invalid_metadata_errors_are_actionable(tmp_path: Path) -> None:
    malformed = tmp_path / "patterns/angular/a/pattern.yaml"
    malformed.parent.mkdir(parents=True)
    malformed.write_text("id: [\n", encoding="utf-8")
    write_pattern(
        tmp_path / "patterns/angular/b/pattern.yaml",
        "unknown-field",
        extra="unexpected: true\n",
    )
    invalid = tmp_path / "patterns/angular/c/pattern.yaml"
    write_pattern(invalid, "invalid-pattern")
    invalid.write_text(
        invalid.read_text(encoding="utf-8").replace("status: approved", "status: active"),
        encoding="utf-8",
    )

    with pytest.raises(PatternValidationError) as captured:
        source(tmp_path).load()

    assert [(issue.path, issue.code) for issue in captured.value.issues] == [
        ("patterns/angular/a/pattern.yaml", "malformed_pattern_yaml"),
        ("patterns/angular/b/pattern.yaml", "unknown_metadata_fields"),
        ("patterns/angular/c/pattern.yaml", "invalid_pattern"),
    ]
    assert "status" in captured.value.issues[-1].message
