import pytest

from smc.application.hybrid_planning_search import HybridPlanningSearch
from smc.domain.artifact import ArtifactClassification, RepositoryArtifact
from smc.domain.relationship import ArtifactRelationship


def artifact(path, *, role="production", quality="approved_candidate"):
    return RepositoryArtifact(
        id=path,
        path=path,
        artifact_type="service",
        classification=ArtifactClassification(
            role=role,
            quality=quality,
            confidence=1,
            reasons=({"code": "path_role", "path": path, "detail": "fixture"},),
        ),
    )


def test_graph_neighbors_add_sources_without_lexical_matches_and_keep_trace():
    artifacts = (artifact("a.java"), artifact("b.java"))
    edge = ArtifactRelationship(
        source_id="a.java",
        target_id="b.java",
        kind="imports",
        confidence=1,
        reason="declared import",
    )
    search = HybridPlanningSearch(artifacts, (edge,))
    result = search.search(
        {"a.java": "availability", "b.java": "class Scheduler {}"}, ("availability",)
    )
    assert {item.path for item in result} == {"a.java", "b.java"}
    assert next(item for item in result if item.path == "b.java").lines() == {
        1: "class Scheduler {}"
    }
    assert search.trace["recency"] == "unavailable"
    assert next(item for item in search.trace["candidates"] if item["path"] == "b.java")[
        "graph_neighbor"
    ]


def test_hard_filters_and_duplicate_content_run_before_semantic_provider():
    calls = []

    class Embeddings:
        def embed(self, texts):
            calls.extend(texts)
            return [[1.0, 0.0] for _ in texts]

    search = HybridPlanningSearch(
        (
            artifact("a.java"),
            artifact("duplicate.java"),
            artifact("mock.java", role="mock", quality="forbidden"),
        ),
        embeddings=Embeddings(),
    )
    result = search.search(
        {"a.java": "safe", "duplicate.java": "safe", "mock.java": "secret mock"}, ("availability",)
    )
    assert [item.path for item in result] == ["a.java"]
    assert calls == ["availability", "a.java\nsafe"]
    assert search.trace["excluded"] == [
        {"path": "duplicate.java", "reason": "duplicate_content"},
        {"path": "mock.java", "reason": "hard_filter"},
    ]


def test_reranker_reorders_only_admitted_candidates_with_explicit_scores():
    class Reranker:
        def score(self, query, documents):
            assert query == "availability"
            assert len(documents) == 2
            return [0.1, 0.9]

    search = HybridPlanningSearch((artifact("a.java"), artifact("b.java")), reranker=Reranker())
    result = search.search(
        {"a.java": "availability a", "b.java": "availability b"}, ("availability",)
    )
    assert [item.path for item in result] == ["b.java", "a.java"]
    assert search.trace["candidates"][0]["reranker_score"] == 0.9


@pytest.mark.parametrize(
    "vectors", [[], [[0.0], [0.0]], [[1.0], [1.0, 2.0]], [[1.0], [float("nan")]]]
)
def test_invalid_semantic_evidence_fails_closed(vectors):
    class Embeddings:
        def embed(self, texts):
            return vectors

    search = HybridPlanningSearch((artifact("a.java"),), embeddings=Embeddings())
    with pytest.raises(ValueError):
        search.search({"a.java": "source"}, ("availability",))


def test_shared_constants_do_not_displace_explicit_identifier_evidence():
    names = ["Constants.java", "AvailabilityRepository.java", *[f"auth{i}.java" for i in range(20)]]
    artifacts = tuple(artifact(name) for name in names)
    edges = tuple(
        ArtifactRelationship(
            source_id="Constants.java",
            target_id=name,
            kind="imports",
            confidence=1,
            reason="import",
        )
        for name in names[1:]
    )
    contents = {name: "import Constants; // availability " + name for name in names}
    contents["Constants.java"] = "int POLL_INTERVAL_SECONDS = 900; // availability"
    contents["AvailabilityRepository.java"] = "divide(POLL_INTERVAL_SECONDS);"
    search = HybridPlanningSearch(artifacts, edges)
    result = search.search(contents, ("poll_interval_seconds", "availability"))
    assert [item.path for item in result[:2]] == ["Constants.java", "AvailabilityRepository.java"]
    assert all(item["identifier_anchor"] for item in search.trace["candidates"][:2])
