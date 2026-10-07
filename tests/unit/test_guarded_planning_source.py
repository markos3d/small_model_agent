from pathlib import Path

import pytest

from smc.adapters.filesystem.guarded_planning_source import GuardedPlanningSource
from smc.application.plan_repository_task import PlanningFailure
from smc.application.repository_tools import RepositoryTools
from smc.application.tool_governor import ToolGovernor, ToolPolicyFailure
from smc.domain.fingerprint import fingerprint_source_text
from smc.domain.relationship import ArtifactRelationship, RelationshipKind
from tests.unit.test_experimental_tool_runner import artifact


@pytest.fixture
def source(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/Invoice.java").write_text("class Invoice {}", encoding="utf-8")
    fingerprint = fingerprint_source_text("src/Invoice.java", "class Invoice {}", size_bytes=16)
    return GuardedPlanningSource(tmp_path, (fingerprint,))


def test_reads_fingerprint_verified_content_and_rejects_changes(source, tmp_path):
    assert source.read("src/Invoice.java") == "class Invoice {}"
    (tmp_path / "src/Invoice.java").write_text("changed", encoding="utf-8")
    with pytest.raises(PlanningFailure, match="source_changed"):
        source.read("src/Invoice.java")


@pytest.mark.parametrize(
    "path",
    [
        "../outside",
        "/etc/passwd",
        "C:/file",
        "src\\Invoice.java",
        "src/./Invoice.java",
        "src",
        "missing",
    ],
)
def test_non_normalized_external_and_non_files_are_rejected(source, path):
    with pytest.raises(PlanningFailure):
        source.read(path)


@pytest.mark.parametrize(
    "ignore,content",
    [
        (".gitignore", "src/\n"),
        (".smcignore", "*.java\n"),
        ("src/.gitignore", "Invoice.java\n"),
    ],
)
def test_new_ignore_rules_block_old_index(source, tmp_path, ignore, content):
    (tmp_path / ignore).write_text(content, encoding="utf-8")
    with pytest.raises(PlanningFailure, match="source_unavailable"):
        source.read("src/Invoice.java")


@pytest.mark.parametrize("kind", ["is_symlink", "is_junction"])
@pytest.mark.parametrize("part", ["src", "Invoice.java"])
def test_link_components_are_rejected_before_content_open(source, monkeypatch, kind, part):
    original = getattr(Path, kind)
    monkeypatch.setattr(Path, kind, lambda self: self.name == part or original(self))
    with pytest.raises(PlanningFailure, match="source_unavailable"):
        source.read("src/Invoice.java")


def test_symlink_to_outside_is_rejected(source, tmp_path):
    outside = tmp_path.parent / f"{tmp_path.name}-outside.java"
    outside.write_text("outside", encoding="utf-8")
    linked = tmp_path / "src/Link.java"
    try:
        linked.symlink_to(outside)
    except OSError:
        pytest.skip("Windows symlink permission unavailable")
    with pytest.raises(PlanningFailure):
        source.read("src/Link.java")


@pytest.mark.parametrize(
    "tool,args",
    [
        ("find_files", {"pattern": "*.java"}),
        ("find_symbol", {"query": "Invoice"}),
        ("read_file", {"path": "src/Invoice.java"}),
        ("search_code", {"query": "Invoice"}),
    ],
)
def test_tools_do_not_return_stale_metadata_or_content(source, tmp_path, tool, args):
    (tmp_path / "src/Invoice.java").write_text("changed", encoding="utf-8")
    governor = ToolGovernor(
        RepositoryTools(source, (artifact(),), (), (), (), verify_metadata=True).definitions()
    )
    with pytest.raises(ToolPolicyFailure):
        governor.call(tool, args)


def test_find_files_is_bounded_filters_ineligible_and_reports_truncation():
    class NeverRead:
        def read(self, path):
            raise AssertionError("metadata-only caller")

    artifacts = tuple(artifact(f"src/{i:03}.java") for i in range(101)) + (
        artifact("mock/a.java", "mock"),
    )
    governor = ToolGovernor(RepositoryTools(NeverRead(), artifacts, (), (), ()).definitions())
    result = governor.call("find_files", {"pattern": "*.java"})
    assert len(result["paths"]) == 100 and result["truncated"]
    assert result["paths"][0] == "src/000.java"
    assert result["scope"] == {
        "kind": "admitted_index",
        "repository_complete": False,
        "eligible_path_count": 101,
    }
    assert "empty_result_reason" not in result
    with pytest.raises(ToolPolicyFailure, match="invalid_arguments"):
        governor.call("find_files", {"pattern": "../*"})


@pytest.mark.parametrize("pattern", ["*Test.java", "**/*.sql", "*Missing.java"])
def test_empty_file_search_does_not_establish_repository_absence(source, tmp_path, pattern):
    # Real excluded and unindexed files exist, but neither may be read or disclosed.
    (tmp_path / "test").mkdir()
    (tmp_path / "test/InvoiceTest.java").write_text("private test", encoding="utf-8")
    (tmp_path / "src/schema.sql").write_text("private schema", encoding="utf-8")
    governor = ToolGovernor(
        RepositoryTools(
            source,
            (artifact(), artifact("test/InvoiceTest.java", "test")),
            (),
            (),
            (),
            verify_metadata=True,
        ).definitions()
    )
    result = governor.call("find_files", {"pattern": pattern})
    assert result["paths"] == [] and result["truncated"] is False
    assert result["scope"] == {
        "kind": "admitted_index",
        "repository_complete": False,
        "eligible_path_count": 1,
    }
    assert result["empty_result_reason"] == "no_matches_in_admitted_index"
    assert "does not establish repository absence" in result["note"]
    assert "changing the pattern cannot expose them" in result["note"]
    for path in ("test/InvoiceTest.java", "src/schema.sql"):
        assert path not in str(result)
        with pytest.raises(ToolPolicyFailure, match="tool_failed"):
            governor.call("read_file", {"path": path})


def test_graph_verifies_both_endpoints_and_never_exposes_ineligible_edges(source, tmp_path):
    peer = "src/Peer.java"
    (tmp_path / peer).write_text("class Peer {}", encoding="utf-8")
    source = GuardedPlanningSource(
        tmp_path,
        (
            fingerprint_source_text("src/Invoice.java", "class Invoice {}", size_bytes=16),
            fingerprint_source_text(peer, "class Peer {}", size_bytes=13),
        ),
    )
    artifacts = (artifact(), artifact(peer), artifact("mock/Fake.java", "mock"))
    edges = tuple(
        ArtifactRelationship(
            source_id="src/Invoice.java",
            target_id=path,
            kind=RelationshipKind.IMPORTS,
            confidence=1,
            reason="fixture",
        )
        for path in (peer, "mock/Fake.java")
    )
    tools = RepositoryTools(source, artifacts, edges, (), (), verify_metadata=True)
    result = ToolGovernor(tools.definitions()).call("inspect_graph", {"query": "Invoice"})
    assert len(result["relationships"]) == 1
    assert result["relationships"][0]["target_id"] == peer
    (tmp_path / peer).write_text("changed", encoding="utf-8")
    with pytest.raises(ToolPolicyFailure, match="source_changed"):
        ToolGovernor(tools.definitions()).call("inspect_graph", {"query": "Invoice"})
