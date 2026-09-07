import pytest

from smc.application.repository_tools import RepositoryTools
from smc.application.tool_governor import ToolGovernor, ToolPolicyFailure
from smc.domain.artifact import ArtifactClassification, RepositoryArtifact
from smc.domain.tool_policy import ToolPhase


def artifact(path, role="production"):
    return RepositoryArtifact(
        id=path,
        path=path,
        artifact_type="class",
        symbols=("Availability",),
        classification=ArtifactClassification(
            role=role,
            quality="approved_candidate",
            confidence=1,
            reasons=({"code": "path_role", "path": path, "detail": "fixture"},),
        ),
    )


class Source:
    def __init__(self):
        self.reads = []

    def read(self, path):
        self.reads.append(path)
        return "class Availability {}\nline two\nline three"

    def instructions(self, paths=()):
        return ""


def test_file_reads_are_bounded_and_cannot_escape_index_or_policy():
    source = Source()
    tools = RepositoryTools(
        source, (artifact("src/a.java"), artifact("src/mock.java", "mock")), (), (), ()
    )
    governor = ToolGovernor(tools.definitions())
    result = governor.call("read_file", {"path": "src/a.java", "start_line": 2, "maximum_lines": 1})
    assert result["lines"] == ["line two"]
    for path in ("../outside", "src/missing.java", "src/mock.java"):
        with pytest.raises(ToolPolicyFailure, match="tool_failed"):
            governor.call("read_file", {"path": path})
    assert source.reads == ["src/a.java"]


def test_search_and_scope_return_evidence_without_source_mutations():
    source = Source()
    tools = RepositoryTools(
        source, (artifact("src/a.java"), artifact("src/mock.java", "mock")), (), (), ()
    )
    governor = ToolGovernor(tools.definitions())
    assert (
        governor.call("search_code", {"query": "Availability"})["matches"][0]["path"]
        == "src/a.java"
    )
    assert source.reads == ["src/a.java"]
    governor.transition(ToolPhase.PLAN)
    scope = governor.call("estimate_change_scope", {"query": "change Availability"})
    assert scope == {
        "estimated_paths": ["src/a.java"],
        "total_paths": 1,
        "truncated": False,
        "verified_change_scope": False,
    }
