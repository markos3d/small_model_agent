import hashlib
import json
from pathlib import Path

import pytest

from smc.adapters.filesystem.planning_source import IndexedPlanningSource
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
