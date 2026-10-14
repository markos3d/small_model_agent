import hashlib
import json
from pathlib import Path

import pytest

from smc.adapters.filesystem.planning_source import IndexedPlanningSource
from smc.adapters.parsers.planning_regions import TreeSitterPlanningRegions
from smc.application.hybrid_planning_search import HybridPlanningSearch
from smc.application.plan_repository_task import (
    PlanningAnswer,
    PlanningFailure,
    ReadOnlyRepositoryPlanner,
)
from smc.domain.artifact import (
    ArtifactClassification,
    ArtifactQuality,
    ArtifactRole,
    EvidenceSignal,
    RepositoryArtifact,
)
from smc.domain.fingerprint import fingerprint_source_text


def artifact(path, role=ArtifactRole.PRODUCTION):
    return RepositoryArtifact(
        id=path,
        path=path,
        artifact_type="class",
        classification=ArtifactClassification(
            role=role,
            quality=ArtifactQuality.APPROVED_CANDIDATE
            if role is ArtifactRole.PRODUCTION
            else ArtifactQuality.FORBIDDEN,
            confidence=1.0,
            reasons=(EvidenceSignal(code="path_role", path=path, detail="fixture"),),
        ),
    )


class Source:
    def __init__(self):
        self.reads = []

    def read(self, path):
        self.reads.append(path)
        return "class Source { int POLL_INTERVAL_SECONDS = 900; /* availability */ }"

    def instructions(self, paths=()):
        return "Read-only. Cite the supplied evidence."


def test_prepare_only_carries_named_stylesheet_evidence_through_governed_search():
    path = "src/price-import.component.scss"
    artifacts = (artifact(path), artifact("src/price-import.mock.scss", ArtifactRole.MOCK))

    class StyleSource(Source):
        def read(self, relative):
            assert relative == path
            return ".action { outline: 2px solid var(--accent); }"

    class NoModel:
        def count(self, messages):
            raise AssertionError("prepare-only must not tokenize")

        def answer(self, messages, maximum_output):
            raise AssertionError("prepare-only must not generate")

    result = ReadOnlyRepositoryPlanner(
        StyleSource(), NoModel(), artifacts, search=HybridPlanningSearch(artifacts)
    ).plan("Review price import styles", prepare_only=True)
    assert [item["path"] for item in result["selected_evidence"]] == [path]
    assert result["selected_evidence"][0]["path_matched_terms"] == ("import", "price")
    assert "1: .action { outline: 2px solid var(--accent); }" in result["messages"][1]["content"]
    assert result["model_invoked"] is False


def test_symbol_grounding_does_not_discard_terms_naming_an_indexed_file():
    path = "src/price-import.component.scss"
    artifacts = (
        artifact(path),
        artifact("src/shared.ts").model_copy(update={"symbols": ("ReviewEvent",)}),
    )

    class StyleSource(Source):
        def read(self, relative):
            return ".action { outline: none; }" if relative == path else "// review event"

    result = ReadOnlyRepositoryPlanner(
        StyleSource(), Model(), artifacts, search=HybridPlanningSearch(artifacts)
    ).plan("Review price import styles", prepare_only=True)
    assert path in [item["path"] for item in result["selected_evidence"]]
    assert {"price", "import"} <= set(result["search_terms"])


def test_grounding_retains_descriptive_words_next_to_query_symbols_in_source():
    path = "src/WindowQuery.ts"
    artifacts = (artifact(path).model_copy(update={"symbols": ("WindowQuery",)}),)

    class WindowSource(Source):
        def read(self, relative):
            return (
                "// inclusive window contract\n"
                "// dense window response\n"
                "// unrelated narrative noise"
            )

    result = ReadOnlyRepositoryPlanner(WindowSource(), Model(), artifacts).plan(
        "Review inclusive dense window narrative", prepare_only=True
    )
    assert {"inclusive", "dense", "window"} <= set(result["search_terms"])
    assert "narrative" not in result["search_terms"]


class Model:
    def __init__(self, limit=32768, finish="stop"):
        self.limit = limit
        self.finish = finish
        self.messages = []

    def count(self, messages):
        return 100 + messages[1]["content"].count('"path":') * 100, self.limit

    def answer(self, messages, maximum_output):
        self.messages = messages
        return PlanningAnswer(json.dumps(plan_proposal()), self.finish, 300, 30)


def test_budget_compaction_keeps_parsed_method_and_never_parses_forbidden_source():
    path = "src/Transfer.java"
    text = "\n".join(
        ["// transfer error" for _ in range(40)]
        + [
            "class Transfer {",
            "  int transfer(int amount) {",
            "    if (amount < 0) {",
            '      throw new IllegalArgumentException("error");',
            "    }",
            "    return amount;",
            "  }",
            "}",
        ]
    )

    class TransferSource(Source):
        def read(self, relative):
            assert relative == path
            return text

    class Regions(TreeSitterPlanningRegions):
        def regions(self, relative, content):
            assert relative == path and content == text
            return super().regions(relative, content)

    class TightModel(Model):
        def count(self, messages):
            raw = messages[1]["content"].split("Source evidence:\n", 1)[1]
            evidence, _ = json.JSONDecoder().raw_decode(raw)
            line_count = sum(
                len(excerpt.splitlines()) for item in evidence for excerpt in item["excerpts"]
            )
            return (900 if line_count > 12 else 400), 1000

    model = TightModel()
    result = ReadOnlyRepositoryPlanner(
        TransferSource(),
        model,
        (artifact(path), artifact("src/Transfer.mock.java", ArtifactRole.MOCK)),
        regions=Regions(),
    ).plan("Investigate transfer error", maximum_tokens=1000, maximum_output=200, evidence_rounds=1)
    raw = model.messages[1]["content"].split("Source evidence:\n", 1)[1]
    supplied, _ = json.JSONDecoder().raw_decode(raw)
    lines = supplied[0]["excerpts"][0].splitlines()
    assert '44:       throw new IllegalArgumentException("error");' in lines
    assert "47:   }" in lines
    assert len(lines) <= 12
    assert result["source_modified"] is False


def test_short_technical_acronym_survives_query_grounding():
    path = "src/PriceCsvParser.java"
    artifacts = (artifact(path).model_copy(update={"symbols": ("PriceCsvParser",)}),)
    result = ReadOnlyRepositoryPlanner(Source(), Model(), artifacts).plan(
        "Investigate price CSV imports", prepare_only=True
    )
    assert "csv" in result["search_terms"]


@pytest.mark.parametrize("hybrid", [False, True])
def test_database_field_query_retrieves_camel_case_application_usage(hybrid):
    path = "src/ScopeValidator.java"
    artifacts = (artifact(path).model_copy(update={"symbols": ("ScopeValidator",)}),)

    class ScopeSource(Source):
        def read(self, relative):
            return "return record.getPlantId() != null && record.getDeviceId() != null;"

    result = ReadOnlyRepositoryPlanner(
        ScopeSource(),
        Model(),
        artifacts,
        search=HybridPlanningSearch(artifacts) if hybrid else None,
    ).plan("Review scope validation for plant_id and device_id", prepare_only=True)
    assert [item["path"] for item in result["selected_evidence"]] == [path]
    assert {"plant_id", "device_id"} <= set(result["selected_evidence"][0]["matched_terms"])
    assert "record.getPlantId()" in result["messages"][1]["content"]
    assert result["model_invoked"] is False


def test_named_hyphenated_feature_is_kept_as_one_path_identifier():
    path = "src/components/price-import/price-import.component.scss"
    artifacts = (artifact(path), artifact("src/PriceService.java"))

    class FeatureSource(Source):
        def read(self, relative):
            if relative == path:
                return ".action { outline: none; }"
            return "\n".join(["// price import keyboard styling"] * 5)

    result = ReadOnlyRepositoryPlanner(
        FeatureSource(), Model(), artifacts, search=HybridPlanningSearch(artifacts)
    ).plan("Plan price-import keyboard styling", prepare_only=True)
    assert "price-import" in result["search_terms"]
    assert result["selected_evidence"][0]["path"] == path


@pytest.mark.parametrize("hybrid", [False, True])
def test_explicit_migration_task_reads_neutral_sql_evidence(hybrid):
    path = "db/001-prices.sql"
    item = artifact(path).model_copy(
        update={
            "classification": ArtifactClassification(
                role=ArtifactRole.MIGRATION,
                quality=ArtifactQuality.NEUTRAL,
                confidence=1.0,
                reasons=(EvidenceSignal(code="path_role", path=path, detail="migration"),),
            )
        }
    )

    class SqlSource(Source):
        def read(self, relative):
            assert relative == path
            return "CREATE TABLE prices (plant_id bigint);"

    planner = ReadOnlyRepositoryPlanner(
        SqlSource(),
        Model(),
        (item,),
        search=HybridPlanningSearch((item,)) if hybrid else None,
    )
    result = planner.plan("Plan an additive migration for prices", prepare_only=True)
    assert [entry["path"] for entry in result["selected_evidence"]] == [path]


@pytest.mark.parametrize("task", ["Review prices", "Review JSON schema for prices"])
def test_unrelated_task_and_model_followup_cannot_open_migration_scope(task):
    sql_path = "db/001-prices.sql"
    sql = artifact(sql_path).model_copy(
        update={
            "classification": ArtifactClassification(
                role=ArtifactRole.MIGRATION,
                quality=ArtifactQuality.NEUTRAL,
                confidence=1,
                reasons=(EvidenceSignal(code="path_role", path=sql_path, detail="migration"),),
            )
        }
    )
    artifacts = (artifact("src/prices.ts"), sql)

    class RestrictedSource(Source):
        def read(self, path):
            assert path != sql_path
            return "int POLL_INTERVAL_SECONDS = 900; // prices migration schema"

    class MigrationFollowup(Model):
        def answer(self, messages, maximum_output):
            assert sql_path not in messages[1]["content"]
            return PlanningAnswer(
                json.dumps(plan_proposal(("migration", "schema"))), "stop", 10, 10
            )

    search = HybridPlanningSearch(artifacts)
    ReadOnlyRepositoryPlanner(
        RestrictedSource(), MigrationFollowup(), artifacts, search=search
    ).plan(task)
    assert search.trace["migration_evidence"] is False


def plan_proposal(search_terms=()):
    return {
        "format_identity": "grounded_plan_v1",
        "findings": [
            {
                "claim": "The source declares an interval default.",
                "citations": [{"source_id": "S1", "line": 1, "quote": "POLL_INTERVAL_SECONDS"}],
            }
        ],
        "hypotheses": [],
        "missing_evidence": [
            {"description": "Inspect the implementation.", "search_terms": list(search_terms)}
        ]
        if search_terms
        else [],
        "recommendation": "Inspect callers before changing the interval.",
        "implementation_steps": [],
        "regression_scenarios": [],
    }


class FollowUpSource(Source):
    def read(self, path):
        self.reads.append(path)
        return {
            "src/Constants.java": "int POLL_INTERVAL_SECONDS = 900; // Collector",
            "src/Collector.java": "class Collector { void collect() {} }",
        }[path]


class FollowUpModel(Model):
    def __init__(self, *, invalid_second=False, limit=32768):
        super().__init__(limit)
        self.calls = []
        self.invalid_second = invalid_second

    def answer(self, messages, maximum_output):
        self.calls.append(messages)
        value = plan_proposal(("Collector",))
        if len(self.calls) == 2:
            value["findings"][0]["citations"] = [
                {
                    "source_id": "S2",
                    "line": 1,
                    "quote": "invented" if self.invalid_second else "void collect()",
                }
            ]
            value["missing_evidence"] = []
        return PlanningAnswer(json.dumps(value), "stop", 300, 30)


def follow_up_planner(model):
    return ReadOnlyRepositoryPlanner(
        FollowUpSource(),
        model,
        (artifact("src/Constants.java"), artifact("src/Collector.java")),
    )


def test_validated_missing_evidence_expands_once_and_retains_both_rounds():
    model = FollowUpModel()
    result = follow_up_planner(model).plan("POLL_INTERVAL_SECONDS")
    assert result["complete"] is True
    assert len(model.calls) == len(result["evidence_rounds"]) == 2
    first, second = result["evidence_rounds"]
    assert [item["path"] for item in first["selected_evidence"]] == ["src/Constants.java"]
    assert [item["path"] for item in second["selected_evidence"]] == [
        "src/Constants.java",
        "src/Collector.java",
    ]
    assert "src/Collector.java:1" in result["answer"]
    assert result["evidence_expansion"] == {"status": "expanded", "search_terms": ("collector",)}
    assert result["total_api_prompt_tokens"] == 600
    assert result["total_generated_tokens"] == 60
    for record, messages in zip(result["evidence_rounds"], model.calls, strict=True):
        assert record["messages"] == messages
        assert (
            record["prompt_sha256"]
            == hashlib.sha256(
                json.dumps(messages, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
        )


def test_followup_flood_preserves_backend_cited_by_first_validated_answer():
    backend = "src/ZBackend.java"
    contents = {f"src/Original{index:02}.ts": "const forecast = true;" for index in range(15)}
    contents[backend] = "void forecast() { rejectUnsupported(); }"
    contents.update(
        {f"src/Followup{index:02}.ts": "const NeedleIdentifier = true;" for index in range(30)}
    )

    class Repository(Source):
        def read(self, path):
            return contents[path]

    class ExpandingModel(FollowUpModel):
        def answer(self, messages, maximum_output):
            self.calls.append(messages)
            value = plan_proposal(("NeedleIdentifier",) if len(self.calls) == 1 else ())
            value["findings"][0]["citations"] = [
                {
                    "source_id": "S16" if len(self.calls) == 1 else "S1",
                    "line": 1,
                    "quote": "forecast",
                }
            ]
            return PlanningAnswer(json.dumps(value), "stop", 300, 30)

    model = ExpandingModel()
    result = ReadOnlyRepositoryPlanner(
        Repository(), model, tuple(artifact(path) for path in contents)
    ).plan("Investigate forecast")
    assert result["complete"] is True
    assert len(model.calls) == 2
    final_paths = [item["path"] for item in result["selected_evidence"]]
    assert backend in final_paths
    assert sum("Followup" in path for path in final_paths) == 13
    assert len(final_paths) == 16
    assert result["source_modified"] is False


def test_missing_evidence_blocks_rendered_changes_but_preserves_raw_proposal_for_review():
    class PrematureModel(Model):
        def answer(self, messages, maximum_output):
            value = plan_proposal(("AuditRows",))
            value["recommendation"] = "Close all older historical rows without an audit."
            value["implementation_steps"] = ["UPDATE historical_rows SET end_at = start_at;"]
            value["regression_scenarios"] = ["Verify only the latest winner remains."]
            return PlanningAnswer(json.dumps(value), "stop", 300, 30)

    result = ReadOnlyRepositoryPlanner(
        Source(), PrematureModel(), (artifact("src/Source.java"),)
    ).plan("POLL_INTERVAL_SECONDS", evidence_rounds=1)
    assert result["complete"] is True
    assert result["implementation_status"] == "blocked_missing_evidence"
    assert "UPDATE historical_rows" not in result["answer"]
    assert "Close all older" not in result["answer"]
    assert "latest winner" not in result["answer"]
    assert "Inspect the implementation." in result["answer"]
    assert "UPDATE historical_rows" in result["raw_answer"]
    assert result["proposal"]["implementation_steps"]
    assert result["answer_validation"]["semantic_correctness_verified"] is False


def test_css_followup_retrieves_global_style_without_opening_forbidden_sources():
    contents = {
        "src/Card.ts": "const card = true;",
        "src/theme.scss": ":focus-visible { outline: 2px solid var(--theme-focus); }",
    }

    class Repository(Source):
        def read(self, path):
            assert path in contents
            return contents[path]

    class CssModel(FollowUpModel):
        def answer(self, messages, maximum_output):
            self.calls.append(messages)
            value = plan_proposal(
                ("focus-visible", "--theme-focus") if len(self.calls) == 1 else ()
            )
            value["findings"][0]["citations"] = [
                {
                    "source_id": "S1" if len(self.calls) == 1 else "S2",
                    "line": 1,
                    "quote": "card" if len(self.calls) == 1 else "--theme-focus",
                }
            ]
            return PlanningAnswer(json.dumps(value), "stop", 300, 30)

    model = CssModel()
    result = ReadOnlyRepositoryPlanner(
        Repository(),
        model,
        (
            *tuple(artifact(path) for path in contents),
            artifact("mock/theme.scss", ArtifactRole.MOCK),
        ),
    ).plan("Review card keyboard hints")
    assert result["complete"] is True
    assert result["implementation_status"] == "unverified_proposal"
    assert len(model.calls) == 2
    assert result["evidence_expansion"]["search_terms"] == ("focus-visible", "--theme-focus")
    assert [item["path"] for item in result["selected_evidence"]] == list(contents)


def test_follow_up_term_limit_covers_separate_evidence_gaps():
    class MultipleGapModel(FollowUpModel):
        def answer(self, messages, maximum_output):
            answer = super().answer(messages, maximum_output)
            if len(self.calls) == 1:
                value = json.loads(answer.text)
                value["missing_evidence"] = [
                    {
                        "description": "Inspect broad references.",
                        "search_terms": [f"A{index}AA" for index in range(6)],
                    },
                    {"description": "Inspect the collector.", "search_terms": ["Collector"]},
                ]
                return PlanningAnswer(
                    json.dumps(value),
                    answer.finish_reason,
                    answer.prompt_tokens,
                    answer.generated_tokens,
                )
            return answer

    model = MultipleGapModel()
    result = follow_up_planner(model).plan("POLL_INTERVAL_SECONDS")
    assert len(model.calls) == 2
    assert result["evidence_expansion"]["status"] == "expanded"
    assert "collector" in result["evidence_expansion"]["search_terms"]
    assert len(result["evidence_expansion"]["search_terms"]) == 6


def test_one_round_mode_preserves_unresolved_gaps_without_follow_up():
    model = FollowUpModel()
    result = follow_up_planner(model).plan("POLL_INTERVAL_SECONDS", evidence_rounds=1)
    assert len(model.calls) == 1
    assert result["complete"] is True
    assert result["evidence_status"] == "missing_evidence_reported"
    assert result["evidence_expansion"]["status"] == "round_limit_reached"


def test_expansion_that_cannot_add_lines_within_budget_does_not_invoke_model_again():
    model = FollowUpModel(limit=300)
    result = follow_up_planner(model).plan(
        "POLL_INTERVAL_SECONDS",
        maximum_tokens=500,
        maximum_output=100,
    )
    assert len(model.calls) == 1
    assert result["complete"] is True
    assert result["evidence_expansion"]["status"] == "no_additional_evidence_within_budget"
    assert result["total_generated_tokens"] == 30


def test_invalid_follow_up_does_not_reuse_previous_valid_answer_as_final():
    model = FollowUpModel(invalid_second=True)
    result = follow_up_planner(model).plan("POLL_INTERVAL_SECONDS")
    assert len(model.calls) == 2
    assert result["complete"] is False
    assert result["answer"] == ""
    assert result["proposal"] is None
    assert result["incomplete_reason"] == "answer_validation_failed"
    assert result["evidence_rounds"][0]["answer_validation"]["status"] == "valid"
    assert result["answer_validation"]["status"] == "invalid_citations"


@pytest.mark.parametrize("rounds", [0, 3, True, 1.5])
def test_invalid_round_limit_fails_before_reading_sources(rounds):
    source = Source()
    with pytest.raises(PlanningFailure, match="invalid_request"):
        ReadOnlyRepositoryPlanner(source, Model(), (artifact("src/a.java"),)).plan(
            "availability",
            evidence_rounds=rounds,
        )
    assert source.reads == []


def test_uncited_model_claim_is_not_a_completed_plan():
    class UnsupportedAnswerModel(Model):
        def answer(self, messages, maximum_output):
            return PlanningAnswer(
                "All collectors always poll every fifteen minutes.", "stop", 300, 30
            )

    result = ReadOnlyRepositoryPlanner(
        Source(), UnsupportedAnswerModel(), (artifact("src/Constants.java"),)
    ).plan("POLL_INTERVAL_SECONDS")
    assert result["complete"] is False
    assert result["answer_validation"]["status"] == "invalid_schema"
    assert result["answer"] == ""
    assert "All collectors" in result["raw_answer"]


def test_reads_only_safe_indexed_production_sources_and_preserves_instructions():
    source, model = Source(), Model()
    result = ReadOnlyRepositoryPlanner(
        source,
        model,
        (
            artifact("src/Source.java"),
            artifact("src/Mock.java", ArtifactRole.MOCK),
            artifact("src/Demo.java", ArtifactRole.DEMO),
            artifact("src/Test.java", ArtifactRole.TEST),
        ),
    ).plan("Investigate POLL_INTERVAL_SECONDS availability")
    assert source.reads == ["src/Source.java"]
    assert result["selected_evidence"][0]["matched_terms"] == (
        "availability",
        "poll_interval_seconds",
    )
    assert "Read-only. Cite the supplied evidence." in model.messages[0]["content"]
    assert "1: class Source" in model.messages[1]["content"]
    assert result["source_modified"] is False
    assert result["tests_executed"] is False


def test_budget_excludes_whole_low_ranked_evidence_and_marks_truncation():
    source, model = Source(), Model(limit=300, finish="length")
    result = ReadOnlyRepositoryPlanner(
        source, model, (artifact("src/a.java"), artifact("src/b.java"))
    ).plan("availability", maximum_tokens=500, maximum_output=100)
    assert len(result["selected_evidence"]) == 1
    assert result["excluded_by_budget_or_limit"] == 1
    assert result["complete"] is False
    assert "Read-only." in model.messages[0]["content"]


@pytest.mark.parametrize(("padding", "budget"), [(0, 5000), (180, 10000)])
def test_budget_compacts_large_excerpts_before_dropping_relevant_files(padding, budget):
    class LargeSource(Source):
        def read(self, path):
            return "int POLL_INTERVAL_SECONDS = 900;\n" + "\n".join(
                f"void method{i}() {{ /* availability {'x' * padding} */ }}" for i in range(100)
            )

    class EvidenceSizeModel(Model):
        def count(self, messages):
            return len(messages[1]["content"]), budget

    model = EvidenceSizeModel()
    result = ReadOnlyRepositoryPlanner(
        LargeSource(), model, (artifact("src/a.java"), artifact("src/b.java"))
    ).plan("POLL_INTERVAL_SECONDS availability", maximum_tokens=budget, maximum_output=100)
    assert len(result["selected_evidence"]) == 2
    assert result["excluded_by_budget_or_limit"] == 0
    assert result["complete"] is True
    assert "1: int POLL_INTERVAL_SECONDS = 900;" in model.messages[1]["content"]


def test_no_model_call_without_source_evidence_or_budget():
    model = Model()
    with pytest.raises(PlanningFailure, match="no_source_evidence"):
        ReadOnlyRepositoryPlanner(Source(), model, ()).plan("availability")
    assert model.messages == []
    with pytest.raises(PlanningFailure, match="context_budget_exceeded"):
        ReadOnlyRepositoryPlanner(Source(), Model(limit=50), (artifact("src/a.java"),)).plan(
            "availability"
        )


def test_source_detects_changed_content_and_rejects_escape(tmp_path: Path):
    path = tmp_path / "Source.java"
    text = "class Source {}\n"
    path.write_bytes(text.encode())
    fingerprint = fingerprint_source_text("Source.java", text, size_bytes=len(text.encode()))
    reader = IndexedPlanningSource(tmp_path, (fingerprint,))
    assert reader.read("Source.java") == text
    path.write_text("changed", encoding="utf-8")
    with pytest.raises(PlanningFailure, match="source_changed"):
        reader.read("Source.java")
    with pytest.raises(PlanningFailure, match="source_unavailable"):
        reader._read(str(tmp_path.parent), 100)
    assert hashlib.sha256(text.encode()).hexdigest() == fingerprint.digest


def test_prepare_only_retains_exact_prompt_and_never_contacts_model():
    class UnavailableModel:
        def count(self, messages):
            raise AssertionError("offline preparation must not tokenize remotely")

        def answer(self, messages, maximum_output):
            raise AssertionError("offline preparation must not invoke the model")

    result = ReadOnlyRepositoryPlanner(
        Source(), UnavailableModel(), (artifact("src/a.java"),)
    ).plan(
        "Investigate availability",
        prepare_only=True,
    )
    assert result["model_invoked"] is False
    assert result["token_budget_status"] == "not_checked"
    assert result["messages"][1]["content"].startswith("Investigate availability")
    assert len(result["prompt_sha256"]) == 64
    assert "answer" not in result


def test_symbol_grounding_rejects_natural_language_noise_and_ranks_usage_over_imports():
    class RealisticSource(Source):
        def read(self, path):
            return {
                "src/aNoise.java": "// koji njega elektrane\nimport ProfileConstants;",
                "src/zDashboard.java": (
                    "Double availability;\nsetAvailability(availability);\ngetAvailability();"
                ),
                "src/Constants.java": "int POLL_INTERVAL_SECONDS = 900;",
            }[path]

    artifacts = (
        artifact("src/aNoise.java").model_copy(update={"symbols": ("ProfileConstants",)}),
        artifact("src/zDashboard.java").model_copy(update={"symbols": ("PlantAvailabilityView",)}),
        artifact("src/Constants.java"),
    )
    result = ReadOnlyRepositoryPlanner(RealisticSource(), Model(), artifacts).plan(
        "koji njega elektrane availability ProfileConstants POLL_INTERVAL_SECONDS",
        prepare_only=True,
    )
    assert result["search_terms"] == ("availability", "poll_interval_seconds", "profileconstants")
    assert [item["path"] for item in result["selected_evidence"]] == [
        "src/Constants.java",
        "src/zDashboard.java",
        "src/aNoise.java",
    ]


def test_instructions_include_only_selected_ancestors_with_explicit_scopes(tmp_path: Path):
    for path, text in {
        "AGENTS.md": "Root rules",
        "src/AGENTS.md": "Source rules",
        "src/server/AGENTS.md": "Server rules",
        "src/client/AGENTS.md": "Client rules must not leak",
    }.items():
        destination = tmp_path / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(text, encoding="utf-8")
    reader = IndexedPlanningSource(tmp_path, ())
    result = json.loads(reader.instructions(("src/server/App.java", "src/Shared.java")))
    assert result["root_instructions_present"] is True
    documents = result["instructions"]
    assert [item["path"] for item in documents] == [
        "AGENTS.md",
        "src/AGENTS.md",
        "src/server/AGENTS.md",
    ]
    assert documents[0]["applies_to"] == ["src/Shared.java", "src/server/App.java"]
    assert documents[2]["applies_to"] == ["src/server/App.java"]
    assert documents[2]["sha256"] == hashlib.sha256(b"Server rules").hexdigest()


def test_nested_instructions_load_without_root_and_enforce_aggregate_limit(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/AGENTS.md").write_text("Nested rules", encoding="utf-8")
    reader = IndexedPlanningSource(tmp_path, ())
    result = json.loads(reader.instructions(("src/App.java",)))
    assert result["root_instructions_present"] is False
    assert result["instructions"][0]["content"] == "Nested rules"
    (tmp_path / "AGENTS.md").write_bytes(b"a" * 131070)
    with pytest.raises(PlanningFailure, match="source_unavailable"):
        reader.instructions(("src/App.java",))


@pytest.mark.parametrize("path", ["../external/File.java", "/external/File.java", "C:/x.java"])
def test_instruction_scope_rejects_escaping_paths(tmp_path: Path, path: str):
    with pytest.raises(PlanningFailure, match="source_unavailable"):
        IndexedPlanningSource(tmp_path, ()).instructions((path,))


def test_budget_recounts_scoped_instructions_and_removes_dropped_file_rules():
    class ScopedSource(Source):
        def instructions(self, paths=()):
            return "Root rules. " + ("Large B rules" if "b/B.java" in paths else "A rules")

    class InstructionBudgetModel(Model):
        def count(self, messages):
            return (450 if "Large B rules" in messages[0]["content"] else 200), 500

    model = InstructionBudgetModel()
    result = ReadOnlyRepositoryPlanner(
        ScopedSource(), model, (artifact("a/A.java"), artifact("b/B.java"))
    ).plan("availability", maximum_tokens=500, maximum_output=100)
    assert [item["path"] for item in result["selected_evidence"]] == ["a/A.java"]
    assert "A rules" in model.messages[0]["content"]
    assert "Large B rules" not in model.messages[0]["content"]
    assert result["tokenized_prompt_tokens"] == 200


def test_referenced_instruction_documents_are_loaded_only_for_matching_sources(tmp_path):
    instructions = tmp_path / ".github/instructions"
    instructions.mkdir(parents=True)
    (tmp_path / "AGENTS.md").write_text(
        "[Backend](.github/instructions/backend.instructions.md)\n"
        "[Frontend](.github/instructions/frontend.instructions.md)",
        encoding="utf-8",
    )
    (instructions / "backend.instructions.md").write_text(
        "---\napplyTo: 'src/main/java/**'\n---\nBackend authority",
        encoding="utf-8",
    )
    (instructions / "frontend.instructions.md").write_text(
        "---\napplyTo: 'src/main/webapp/**'\n---\nFrontend authority",
        encoding="utf-8",
    )
    result = json.loads(
        IndexedPlanningSource(tmp_path, ()).instructions(("src/main/java/App.java",))
    )
    assert [item["path"] for item in result["instructions"]] == [
        "AGENTS.md",
        ".github/instructions/backend.instructions.md",
    ]
    assert result["instructions"][1]["applies_to"] == ["src/main/java/App.java"]


def test_one_schema_repair_preserves_invalid_attempt_and_recounts_exact_messages():
    class RepairModel(Model):
        def __init__(self):
            super().__init__()
            self.calls = []

        def answer(self, messages, maximum_output):
            self.calls.append(messages)
            text = "invalid" if len(self.calls) == 1 else json.dumps(plan_proposal())
            return PlanningAnswer(text, "stop", 300, 30)

    model = RepairModel()
    result = ReadOnlyRepositoryPlanner(Source(), model, (artifact("src/a.java"),)).plan(
        "POLL_INTERVAL_SECONDS",
        evidence_rounds=1,
        repair_attempts=1,
    )
    assert result["complete"] is True
    assert result["repair_attempts_used"] == 1
    assert result["total_api_prompt_tokens"] == 600
    assert result["total_generated_tokens"] == 60
    attempts = result["evidence_rounds"][0]["answer_attempts"]
    assert attempts[0]["raw_answer"] == "invalid"
    assert attempts[1]["messages"] == model.calls[1]
    assert model.calls[1][-2] == {"role": "assistant", "content": "invalid"}


def test_grounded_model_receives_same_verified_sources_during_repair_and_is_validated():
    class GroundedModel(Model):
        def __init__(self):
            super().__init__()
            self.grounded_calls = []

        def answer(self, messages, maximum_output):
            raise AssertionError("grounded capability must receive explicit sources")

        def grounded_answer(self, messages, maximum_output, sources):
            self.grounded_calls.append((messages, maximum_output, sources))
            value = plan_proposal()
            if len(self.grounded_calls) == 1:
                value["findings"][0]["citations"][0]["quote"] = "invented quote"
            return PlanningAnswer(json.dumps(value), "stop", 300, 30)

    model = GroundedModel()
    result = ReadOnlyRepositoryPlanner(Source(), model, (artifact("src/Source.java"),)).plan(
        "POLL_INTERVAL_SECONDS", repair_attempts=1, evidence_rounds=1
    )
    assert result["complete"] is True
    assert len(model.grounded_calls) == 2
    assert model.grounded_calls[0][2] is model.grounded_calls[1][2]
    assert model.grounded_calls[0][2] == {
        "S1": {1: "class Source { int POLL_INTERVAL_SECONDS = 900; /* availability */ }"}
    }
    attempts = result["evidence_rounds"][0]["answer_attempts"]
    assert attempts[0]["validation_status"] == "invalid_citations"
    assert attempts[1]["validation_status"] == "valid"


def test_invalid_repair_terminates_after_one_additional_attempt():
    class InvalidModel(Model):
        def __init__(self):
            super().__init__()
            self.calls = 0

        def answer(self, messages, maximum_output):
            self.calls += 1
            return PlanningAnswer("invalid", "stop", 300, 30)

    model = InvalidModel()
    result = ReadOnlyRepositoryPlanner(Source(), model, (artifact("src/a.java"),)).plan(
        "availability",
        repair_attempts=1,
    )
    assert model.calls == 2
    assert result["complete"] is False
    assert result["repair_attempts_used"] == 1


@pytest.mark.parametrize("total_limit,server_limit", [(1000, 2000), (2000, 1000)])
def test_repair_uses_remaining_output_capacity_without_exceeding_either_limit(
    total_limit, server_limit
):
    class BudgetedRepairModel(Model):
        def __init__(self):
            super().__init__()
            self.output_limits = []

        def count(self, messages):
            return (850 if len(messages) > 2 else 500), server_limit

        def answer(self, messages, maximum_output):
            self.output_limits.append(maximum_output)
            text = "invalid" if len(self.output_limits) == 1 else json.dumps(plan_proposal())
            return PlanningAnswer(text, "stop", self.count(messages)[0], 30)

    model = BudgetedRepairModel()
    result = ReadOnlyRepositoryPlanner(Source(), model, (artifact("src/a.java"),)).plan(
        "POLL_INTERVAL_SECONDS",
        maximum_tokens=total_limit,
        maximum_output=200,
        evidence_rounds=1,
        repair_attempts=1,
    )
    assert result["complete"] is True
    assert result["repair_attempts_used"] == 1
    assert model.output_limits == [200, 150]
    attempts = result["evidence_rounds"][0]["answer_attempts"]
    assert [attempt["generation_output_limit"] for attempt in attempts] == [200, 150]
    assert attempts[0]["raw_answer"] == "invalid"
    assert result["generation_output_limit"] == 150
    assert result["maximum_output"] == 200
    assert all(
        attempt["tokenized_prompt_tokens"] + attempt["generation_output_limit"]
        <= min(total_limit, server_limit)
        for attempt in attempts
    )


def test_repair_with_no_output_capacity_does_not_call_model_again():
    class FullRepairModel(Model):
        def __init__(self):
            super().__init__()
            self.calls = 0

        def count(self, messages):
            return (1000 if len(messages) > 2 else 500), 1000

        def answer(self, messages, maximum_output):
            self.calls += 1
            assert self.calls == 1
            return PlanningAnswer("invalid", "stop", 500, 30)

    model = FullRepairModel()
    result = ReadOnlyRepositoryPlanner(Source(), model, (artifact("src/a.java"),)).plan(
        "availability", maximum_tokens=1000, maximum_output=200, repair_attempts=1
    )
    assert result["complete"] is False
    assert result["repair_attempts_used"] == 0
    assert model.calls == 1


@pytest.mark.parametrize("repair_prompt_tokens", [850, 999])
def test_truncated_repair_with_reduced_cap_stays_incomplete_without_another_generation(
    repair_prompt_tokens,
):
    class TruncatedRepairModel(Model):
        def __init__(self):
            super().__init__()
            self.calls = 0

        def count(self, messages):
            return (repair_prompt_tokens if len(messages) > 2 else 500), 1000

        def answer(self, messages, maximum_output):
            self.calls += 1
            if self.calls == 1:
                return PlanningAnswer("invalid", "stop", 500, 30)
            assert self.calls == 2
            assert maximum_output == 1000 - repair_prompt_tokens
            return PlanningAnswer("", "length", repair_prompt_tokens, maximum_output)

    model = TruncatedRepairModel()
    result = ReadOnlyRepositoryPlanner(Source(), model, (artifact("src/a.java"),)).plan(
        "availability", maximum_tokens=1000, maximum_output=200, repair_attempts=1
    )
    assert result["complete"] is False
    assert result["answer_available"] is False
    assert result["incomplete_reason"] == "generation_budget_exhausted"
    assert result["repair_attempts_used"] == 1
    assert len(result["evidence_rounds"]) == 1
    assert model.calls == 2
