import json
from dataclasses import dataclass, field

import pytest

from smc.application.prepare_linked_repository_context import prepare_linked_repository_context
from smc.domain.artifact import RepositoryArtifact
from smc.domain.relationship import ArtifactRelationship, RelationshipKind


def artifact(name, path=None, *, role="production", quality="neutral", symbols=()):
    path = path or f"src/{name}.ts"
    return RepositoryArtifact.model_validate(
        {
            "id": name,
            "path": path,
            "artifact_type": "typescript_source",
            "symbols": symbols,
            "classification": {
                "role": role,
                "quality": quality,
                "confidence": 1,
                "reasons": [{"code": "fixture", "path": path, "detail": "test"}],
            },
        }
    )


def edge(a, b, kind=RelationshipKind.IMPORTS):
    return ArtifactRelationship(
        source_id=a, target_id=b, kind=kind, confidence=1, reason="fixture dependency"
    )


@dataclass
class Source:
    contents: dict = field(default_factory=dict)
    reads: list = field(default_factory=list)

    def read(self, path):
        self.reads.append(path)
        return self.contents.get(path, "source for " + path)


def prepare(artifacts, edges=(), source=None, **kwargs):
    return prepare_linked_repository_context(
        "Investigate invoice calculation",
        tuple(artifacts),
        tuple(edges),
        source or Source(),
        kwargs.pop("count_tokens", lambda text: (len(text.encode()) + 3) // 4),
        maximum_files=kwargs.pop("maximum_files", 10),
        maximum_tokens=kwargs.pop("maximum_tokens", 10000),
        output_reserve=1000,
        **kwargs,
    )


def test_backend_chain_includes_caller_without_lexical_match():
    artifacts = [artifact("invoice"), artifact("service"), artifact("controller")]
    result = prepare(artifacts, [edge("service", "invoice"), edge("controller", "service")])
    assert set(result.paths) == {"src/invoice.ts", "src/service.ts", "src/controller.ts"}
    assert result.paths[0] == "src/service.ts"


def test_component_template_event_bundle_and_duplicate_symbols():
    artifacts = [
        artifact("invoice"),
        artifact("shell"),
        artifact("events"),
        artifact("view"),
        artifact("template", "src/view.html"),
        artifact("view-symbol", "src/view.ts", symbols=("InvoiceView",)),
    ]
    edges = [
        edge("shell", "invoice"),
        edge("invoice", "events"),
        edge("shell", "view"),
        edge("view-symbol", "template", RelationshipKind.USES_TEMPLATE),
    ]
    source = Source()
    result = prepare(artifacts, edges, source)
    assert {
        "src/invoice.ts",
        "src/shell.ts",
        "src/events.ts",
        "src/view.ts",
        "src/view.html",
    } <= set(result.paths)
    assert len(source.reads) == len(set(source.reads))
    view = next(
        i for i in json.loads(result.text)["repository_evidence"] if i["path"] == "src/view.ts"
    )
    assert {r["id"] for r in view["references"]} == {"view", "view-symbol"}


@pytest.mark.parametrize(
    "role,quality", [("mock", "neutral"), ("test", "approved"), ("production", "forbidden")]
)
def test_excluded_sibling_blocks_entire_source_and_graph_traversal(role, quality):
    artifacts = [
        artifact("invoice"),
        artifact("bad"),
        artifact("bad-sibling", "src/bad.ts", role=role, quality=quality),
        artifact("hidden"),
    ]
    source = Source()
    result = prepare(artifacts, [edge("invoice", "bad"), edge("bad", "hidden")], source)
    assert result.paths == ("src/invoice.ts",)
    assert source.reads == ["src/invoice.ts"]


def test_deterministic_cycles_order_and_file_limit():
    artifacts = [artifact("invoice"), artifact("a"), artifact("b"), artifact("c")]
    edges = [edge("invoice", "a"), edge("a", "b"), edge("b", "invoice"), edge("b", "c")]
    result = prepare(artifacts, edges, maximum_files=3)
    other = prepare(reversed(artifacts), reversed(edges), maximum_files=3)
    assert result == other
    assert len(result.paths) == 3


def test_section_budget_and_serialized_packet_budget_are_independent():
    artifacts = [artifact("invoice"), artifact("invoice-other")]
    source = Source({"src/invoice.ts": "x" * 16000})
    result = prepare(artifacts, source=source)
    assert "src/invoice.ts" not in result.paths
    assert result.evidence_estimated_tokens <= result.evidence_capacity_tokens
    assert result.exclusions[0] == ("src/invoice.ts", "evidence_budget")
    result = prepare(artifacts, count_tokens=lambda t: 9500 if "content" in t else 20)
    assert result.paths == ()
    assert result.estimated_tokens == 20
    assert all(reason == "context_budget" for _, reason in result.exclusions)


def test_missing_endpoint_and_invalid_estimate_fail_closed():
    with pytest.raises(ValueError, match="endpoint"):
        prepare([artifact("invoice")], [edge("invoice", "missing")])
    with pytest.raises(ValueError, match="estimate"):
        prepare([artifact("invoice")], count_tokens=lambda _: -1)


def test_unrelated_graph_is_not_a_source_of_candidates():
    result = prepare([artifact("invoice"), artifact("a"), artifact("b")], [edge("a", "b")])
    assert result.paths == ("src/invoice.ts",)
    assert prepare([artifact("a"), artifact("b")], [edge("a", "b")]).paths == ()


def test_shared_caller_beats_first_incidental_hit_and_keeps_multiple_seeds():
    artifacts = [
        artifact("invoice-a"),
        artifact("invoice-b"),
        artifact("invoice-c"),
        artifact("shared"),
        artifact("incidental"),
        artifact("noise"),
    ]
    edges = [
        edge("shared", "invoice-a"),
        edge("shared", "invoice-b"),
        edge("shared", "invoice-c"),
        edge("incidental", "invoice-a"),
        edge("incidental", "noise"),
    ]
    result = prepare(artifacts, edges, maximum_files=4)
    assert result.paths == (
        "src/shared.ts",
        "src/invoice-a.ts",
        "src/invoice-b.ts",
        "src/invoice-c.ts",
    )


def test_source_failure_does_not_return_partial_context():
    class BrokenSource:
        def read(self, path):
            raise ValueError("source_changed")

    with pytest.raises(ValueError, match="source_changed"):
        prepare([artifact("invoice")], source=BrokenSource())
