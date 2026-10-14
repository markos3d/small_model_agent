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


def test_parallel_relationships_use_strongest_confidence_independent_of_index_order():
    artifacts = (artifact("a.java"), artifact("b.java"), artifact("c.java"))
    edges = tuple(
        ArtifactRelationship(
            source_id=source,
            target_id=target,
            kind=kind,
            confidence=confidence,
            reason="indexed relationship",
        )
        for source, target, kind, confidence in (
            ("a.java", "b.java", "imports", 1.0),
            ("b.java", "a.java", "same_feature_module", 0.2),
            ("a.java", "c.java", "imports", 0.6),
        )
    )
    contents = {"a.java": "availability", "b.java": "class B {}", "c.java": "class C {}"}
    forward = HybridPlanningSearch(artifacts, edges)
    reverse = HybridPlanningSearch(artifacts, tuple(reversed(edges)))
    assert forward.search(contents, ("availability",)) == reverse.search(
        contents, ("availability",)
    )
    assert forward.trace == reverse.trace
    scores = {item["path"]: item["graph_score"] for item in forward.trace["candidates"]}
    assert scores["b.java"] == 0.5
    assert scores["c.java"] == 0.3


def test_same_file_and_zero_confidence_edges_do_not_dilute_graph_evidence():
    artifacts = (
        artifact("a.java"),
        artifact("a.java").model_copy(update={"id": "a-symbol"}),
        artifact("b.java"),
        artifact("c.java"),
    )
    edges = tuple(
        ArtifactRelationship(
            source_id="a.java",
            target_id=target,
            kind="imports",
            confidence=confidence,
            reason="indexed relationship",
        )
        for target, confidence in (("a-symbol", 1.0), ("b.java", 1.0), ("c.java", 0.0))
    )
    search = HybridPlanningSearch(artifacts, edges)
    result = search.search(
        {"a.java": "availability", "b.java": "class B {}", "c.java": "class C {}"},
        ("availability",),
    )
    assert {item.path for item in result} == {"a.java", "b.java"}
    scores = {item["path"]: item["graph_score"] for item in search.trace["candidates"]}
    assert scores == {"b.java": 1.0, "a.java": 0.0}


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


def test_path_only_matches_still_pass_hard_filters_before_external_reranking():
    class Reranker:
        def score(self, query, documents):
            assert documents == ["1: .safe {}"]
            return [1.0]

    search = HybridPlanningSearch(
        (
            artifact("price-import.scss"),
            artifact("price-import.mock.scss", role="mock", quality="forbidden"),
        ),
        reranker=Reranker(),
    )
    result = search.search(
        {"price-import.scss": ".safe {}", "price-import.mock.scss": ".forbidden {}"},
        ("price", "import"),
    )
    assert [item.path for item in result] == ["price-import.scss"]
    assert search.trace["identity"] == "live_hybrid_retrieval_v6"
    assert search.trace["candidates"][0]["path_matched_terms"] == ("import", "price")
    assert search.trace["excluded"] == [{"path": "price-import.mock.scss", "reason": "hard_filter"}]


@pytest.mark.parametrize("migration_evidence", [False, True])
def test_migration_scope_filters_sources_before_embedding_calls(migration_evidence):
    calls = []

    class Embeddings:
        def embed(self, texts):
            calls.extend(texts)
            return [[1.0] for _ in texts]

    artifacts = (
        artifact("db/prices.sql", role="migration", quality="neutral"),
        artifact("db/mock.sql", role="mock", quality="forbidden"),
        artifact("db/unsafe.sql", role="migration", quality="forbidden"),
    )
    search = HybridPlanningSearch(artifacts, embeddings=Embeddings())
    result = search.search(
        {
            "db/prices.sql": "CREATE TABLE prices(id bigint);",
            "db/mock.sql": "mock content",
            "db/unsafe.sql": "unsafe content",
        },
        ("prices",),
        migration_evidence=migration_evidence,
    )
    assert [item.path for item in result] == (["db/prices.sql"] if migration_evidence else [])
    assert calls == (
        ["prices", "db/prices.sql\nCREATE TABLE prices(id bigint);"] if migration_evidence else []
    )


def test_explicit_migration_keeps_table_definitions_in_bounded_selection():
    names = [f"service{i}.java" for i in range(20)]
    artifacts = tuple(artifact(name) for name in names) + (
        artifact("db/schema.sql", role="migration", quality="neutral"),
        artifact("db/unrelated.sql", role="migration", quality="neutral"),
    )
    contents = {name: "price validation\n" * 5 + name for name in names}
    contents["db/schema.sql"] = "CREATE TABLE price (id bigint);"
    contents["db/unrelated.sql"] = "CREATE TABLE weather (id bigint);"
    search = HybridPlanningSearch(artifacts)
    result = search.search(contents, ("price", "validation"), migration_evidence=True)
    assert "db/schema.sql" in {item.path for item in result[:16]}
    assert "db/unrelated.sql" not in {item.path for item in result}


def test_migration_definition_priority_does_not_override_identifier_anchors():
    artifacts = (
        artifact("service.java"),
        artifact("db/schema.sql", role="migration", quality="neutral"),
    )
    search = HybridPlanningSearch(artifacts)
    result = search.search(
        {"service.java": "validate PRICE_KEY;", "db/schema.sql": "CREATE TABLE price (id bigint);"},
        ("price_key", "price"),
        migration_evidence=True,
    )
    assert [item.path for item in result] == ["service.java", "db/schema.sql"]


@pytest.mark.parametrize(
    ("text", "definition"),
    [
        ("CREATE TABLE price (id bigint);", True),
        ('create unlogged table IF NOT EXISTS "price" (id bigint);', True),
        ("CREATE /* comment */ TEMPORARY TABLE price (id bigint);", True),
        ("-- CREATE TABLE price (id bigint);\nSELECT price;", False),
        ("/* outer /* inner */ CREATE TABLE price(id bigint); */ SELECT price;", False),
        ("SELECT 'CREATE TABLE price(id bigint);';", False),
        ("DO $$ CREATE TABLE price(id bigint); $$;", False),
        ("DO $body$ CREATE TABLE price(id bigint); $body$;", False),
        ('SELECT "CREATE TABLE price";', False),
        ("CREATE VIEW price AS SELECT 1;", False),
    ],
)
def test_only_visible_table_definitions_receive_migration_priority(text, definition):
    search = HybridPlanningSearch((artifact("db/schema.sql", role="migration", quality="neutral"),))
    search.search({"db/schema.sql": text}, ("price",), migration_evidence=True)
    assert search.trace["candidates"][0]["migration_definition_anchor"] is definition


def test_table_definition_priority_is_bounded_and_survives_reranking():
    class Reranker:
        def score(self, query, documents):
            return [0.0 if "CREATE TABLE" in document else 1.0 for document in documents]

    paths = [f"db/{index}.sql" for index in range(3)]
    artifacts = (artifact("service.java"),) + tuple(
        artifact(path, role="migration", quality="neutral") for path in paths
    )
    search = HybridPlanningSearch(artifacts, reranker=Reranker())
    result = search.search(
        {
            "service.java": "price validation",
            **{
                path: f"CREATE TABLE price{index} (price bigint);"
                for index, path in enumerate(paths)
            },
        },
        ("price",),
        migration_evidence=True,
    )
    assert [item.path for item in result[:2]] == paths[:2]
    assert sum(item["migration_definition_anchor"] for item in search.trace["candidates"]) == 2
