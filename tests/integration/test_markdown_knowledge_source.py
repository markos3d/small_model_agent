import json
from pathlib import Path

import pytest

from smc.adapters.knowledge.markdown_source import MarkdownKnowledgeSource
from smc.domain.errors import KnowledgeValidationError
from smc.domain.knowledge import KnowledgeOrigin

FIXTURE_ROOT = Path(__file__).parents[1] / "fixtures/knowledge_repository"
EXPECTED_PATH = Path(__file__).parents[1] / "fixtures/expected/phase2-knowledge-loading-v1.json"


def source(root: Path) -> MarkdownKnowledgeSource:
    return MarkdownKnowledgeSource(
        root,
        {
            KnowledgeOrigin.COMPANY: root / "knowledge/company",
            KnowledgeOrigin.PROJECT: root / "knowledge/project",
            KnowledgeOrigin.STACK: root / "knowledge/stack",
        },
    )


def render_item(item: object) -> dict[str, str]:
    return {
        "id": item.id,
        "kind": item.kind.value,
        "priority": item.priority.value,
        "source": item.source,
        "status": item.status.value,
    }


def write_item(path: Path, identifier: str, *, extra: str = "") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "---\n"
        f"id: {identifier}\n"
        "kind: rule\n"
        "priority: mandatory\n"
        "status: active\n"
        "scope:\n"
        "  stack:\n"
        "    - angular\n"
        f"{extra}"
        "---\n"
        "Use the approved architecture.\n",
        encoding="utf-8",
    )


def test_fixture_loads_in_versioned_deterministic_order_without_modification(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
    original_rglob = Path.rglob
    fixture_paths = tuple(original_rglob(FIXTURE_ROOT, "*.md"))
    before = {path: path.read_bytes() for path in fixture_paths}

    first = source(FIXTURE_ROOT).load()

    def reversed_rglob(path: Path, pattern: str) -> object:
        return iter(reversed(tuple(original_rglob(path, pattern))))

    monkeypatch.setattr(Path, "rglob", reversed_rglob)
    second = source(FIXTURE_ROOT).load()

    assert [render_item(item) for item in first] == expected["ordered_items"]
    assert {item.id: item.origin for item in first} == {
        "company-spring-security": KnowledgeOrigin.COMPANY,
        "project-customer-boundary": KnowledgeOrigin.PROJECT,
        "stack-angular-facade": KnowledgeOrigin.STACK,
    }
    assert second == first
    assert {path: path.read_bytes() for path in fixture_paths} == before


def test_missing_configured_locations_are_empty_and_files_are_ignored(tmp_path: Path) -> None:
    (tmp_path / "knowledge/company").mkdir(parents=True)
    (tmp_path / "knowledge/company/notes.txt").write_text("not knowledge", encoding="utf-8")

    assert source(tmp_path).load() == ()


def test_duplicate_identifiers_are_reported_for_every_source_in_stable_order(
    tmp_path: Path,
) -> None:
    write_item(tmp_path / "knowledge/stack/z.md", "duplicate-id")
    write_item(tmp_path / "knowledge/company/a.md", "duplicate-id")

    with pytest.raises(KnowledgeValidationError) as captured:
        source(tmp_path).load()

    issues = captured.value.issues
    assert [issue.path for issue in issues] == [
        "knowledge/company/a.md",
        "knowledge/stack/z.md",
    ]
    assert {issue.code for issue in issues} == {"duplicate_knowledge_identifier"}
    assert all("knowledge/company/a.md, knowledge/stack/z.md" in issue.message for issue in issues)


def test_malformed_unknown_and_invalid_front_matter_errors_are_actionable(
    tmp_path: Path,
) -> None:
    malformed = tmp_path / "knowledge/company/malformed.md"
    malformed.parent.mkdir(parents=True)
    malformed.write_text("---\nid: [\n---\nBody\n", encoding="utf-8")
    write_item(
        tmp_path / "knowledge/project/unknown.md",
        "unknown-field",
        extra="unexpected: true\n",
    )
    invalid = tmp_path / "knowledge/stack/invalid.md"
    write_item(invalid, "invalid-item")
    invalid.write_text(
        invalid.read_text(encoding="utf-8").replace("priority: mandatory", "priority: urgent"),
        encoding="utf-8",
    )

    with pytest.raises(KnowledgeValidationError) as captured:
        source(tmp_path).load()

    assert [(issue.path, issue.code) for issue in captured.value.issues] == [
        ("knowledge/company/malformed.md", "malformed_front_matter"),
        ("knowledge/project/unknown.md", "unknown_front_matter_fields"),
        ("knowledge/stack/invalid.md", "invalid_knowledge_item"),
    ]
    assert "priority" in captured.value.issues[-1].message
