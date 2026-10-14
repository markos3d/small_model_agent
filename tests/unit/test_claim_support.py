import json

import pytest

from smc.adapters.parsers.planning_regions import TreeSitterPlanningRegions
from smc.application.claim_support import assess_claim_support
from smc.application.plan_repository_task import (
    PlanningAnswer,
    PlanningFailure,
    ReadOnlyRepositoryPlanner,
)
from smc.application.planning_evidence import focus_planning_evidence, retrieve_planning_evidence
from smc.domain.read_only_plan import ReadOnlyPlanProposal
from tests.unit.test_read_only_repository_plan import Model, Source, artifact, plan_proposal


class Judge(Model):
    def __init__(self, indices=(0,), verdict="insufficient", finish="stop"):
        super().__init__()
        self.indices, self.verdict, self.finish = indices, verdict, finish
        self.audit_calls = []

    def assess_claims(self, messages, maximum_output):
        self.audit_calls.append((messages, maximum_output))
        content = json.loads(messages[1]["content"])
        assert content["source_lines"] == {
            "S1": {"1": "class Source { int POLL_INTERVAL_SECONDS = 900; /* availability */ }"}
        }
        return PlanningAnswer(
            json.dumps(
                {
                    "findings": [
                        {
                            "finding_index": index,
                            "status": self.verdict,
                            "rationale": "Declaration does not prove runtime behavior.",
                        }
                        for index in self.indices
                    ]
                }
            ),
            self.finish,
            40,
            15,
        )


@pytest.mark.parametrize(
    "indices,finish", [((), "stop"), ((0, 0), "stop"), ((1,), "stop"), ((0,), "length")]
)
def test_incomplete_or_invalid_assessment_cannot_approve_claims(indices, finish):
    judge = Judge(indices, "supported", finish)
    proposal = ReadOnlyPlanProposal.model_validate(plan_proposal())
    sources = {"S1": {1: Source().read("src/Test.java")}}
    result = assess_claim_support(judge, "availability", proposal, sources, 10000, 100)
    assert not result.available and result.assessments == ()
    assert result.record["semantic_correctness_verified"] is False


def test_rejected_claim_is_withheld_while_raw_proposal_and_tokens_remain():
    result = ReadOnlyRepositoryPlanner(Source(), Judge(), (artifact("src/Test.java"),)).plan(
        "availability", evidence_rounds=1, verify_claims=True
    )
    assert result["implementation_status"] == "blocked_claim_support"
    assert "The source declares" not in result["answer"]
    assert "The source declares" in result["raw_answer"]
    assert result["proposal"]["findings"]
    assert result["claim_support_assessment"]["status"] == "assessed"
    assert result["total_api_prompt_tokens"] == result["api_prompt_tokens"] + 40
    assert result["total_generated_tokens"] == result["generated_tokens"] + 15


def test_supported_claim_remains_an_unverified_proposal():
    result = ReadOnlyRepositoryPlanner(
        Source(), Judge(verdict="supported"), (artifact("src/Test.java"),)
    ).plan("availability", evidence_rounds=1, verify_claims=True)
    assert result["implementation_status"] == "unverified_proposal"
    assert result["answer_validation"]["semantic_correctness_verified"] is False
    assert "The source declares" in result["answer"]


def test_judge_receives_explicit_zero_based_claim_identity():
    class EchoIdentity(Judge):
        def assess_claims(self, messages, maximum_output):
            findings = json.loads(messages[1]["content"])["findings"]
            assessments = [
                {
                    "finding_index": finding.get("finding_index", index + 1),
                    "status": "supported",
                    "rationale": "Declaration visible.",
                }
                for index, finding in enumerate(findings)
            ]
            return PlanningAnswer(json.dumps({"findings": assessments}), "stop", 10, 10)

    proposal = ReadOnlyPlanProposal.model_validate(plan_proposal())
    result = assess_claim_support(
        EchoIdentity(),
        "availability",
        proposal,
        {"S1": {1: Source().read("src/Test.java")}},
        10000,
        100,
    )
    assert result.available
    assert result.assessments[0].finding_index == 0


def test_unavailable_judge_blocks_changes_without_losing_valid_plan():
    class Unavailable(Judge):
        def assess_claims(self, messages, maximum_output):
            raise PlanningFailure("server_timeout")

    result = ReadOnlyRepositoryPlanner(Source(), Unavailable(), (artifact("src/Test.java"),)).plan(
        "availability", evidence_rounds=1, verify_claims=True
    )
    assert result["complete"]
    assert result["implementation_status"] == "blocked_claim_support"
    assert result["claim_support_assessment"]["reason"] == "server_timeout"


def test_followup_prioritizes_exact_declaration_complete_body_over_callers():
    body = "\n".join(
        [
            "export function fmtRsdOpt(value: number) {",
            *[f"  // explanation {i}" for i in range(110)],
            "  return value;",
            "}",
        ]
    )
    sources = {"src/caller.ts": "fmtRsdOpt(1);\n" * 9, "src/format.ts": body}
    retrieved = retrieve_planning_evidence(sources, ("fmtrsdopt",))
    provider = TreeSitterPlanningRegions()
    focused = focus_planning_evidence(
        retrieved,
        sources,
        ("fmtrsdopt",),
        {path: provider.regions(path, text) for path, text in sources.items()},
    )
    assert focused[0].path == "src/format.ts"
    assert len(focused[0].lines()) == 113
    assert focused[0].lines()[112] == "  return value;"
    assert focused[1].path == "src/caller.ts"


def test_oversized_declaration_keeps_bounded_retrieval_and_no_invalid_parse_inference():
    sources = {"src/long.ts": "export function fmtRsdOpt() {\n" + "// body\n" * 401 + "}\n"}
    provider = TreeSitterPlanningRegions()
    retrieved = retrieve_planning_evidence(sources, ("fmtrsdopt",))
    assert (
        focus_planning_evidence(
            retrieved,
            sources,
            ("fmtrsdopt",),
            {path: provider.regions(path, text) for path, text in sources.items()},
        )
        == retrieved
    )


def test_followup_can_complete_an_already_searched_declaration():
    content = "\n".join(
        [
            "class Example {",
            "  int targetMethod() {",
            *["    // body" for _ in range(110)],
            "    return 42;",
            "  }",
            "}",
        ]
    )

    class LongSource(Source):
        def read(self, path):
            return content

    class RequestBody(Model):
        def __init__(self):
            super().__init__()
            self.calls = []

        def answer(self, messages, maximum_output):
            self.calls.append(messages)
            value = plan_proposal()
            value["findings"][0]["citations"] = [
                {"source_id": "S1", "line": 1, "quote": "class Example"}
            ]
            if len(self.calls) == 1:
                assert "return 42;" not in messages[1]["content"]
                value["missing_evidence"] = [
                    {"description": "Read the full method body.", "search_terms": ["targetMethod"]}
                ]
            else:
                assert "return 42;" in messages[1]["content"]
            return PlanningAnswer(json.dumps(value), "stop", 10, 10)

    model = RequestBody()
    result = ReadOnlyRepositoryPlanner(
        LongSource(),
        model,
        (artifact("src/Example.java").model_copy(update={"symbols": ("targetMethod",)}),),
        follow_up_regions=TreeSitterPlanningRegions(),
    ).plan("Inspect targetMethod")
    assert len(model.calls) == 2
    assert result["evidence_expansion"]["status"] == "expanded"


@pytest.mark.parametrize("bad", ["{bad", '{"findings":[],"findings":[]}', '{"findings":[]}'])
def test_invalid_assessment_is_repaired_once_with_original_sources_and_identity(bad):
    class Repair(Judge):
        def assess_claims(self, messages, maximum_output):
            self.audit_calls.append((messages, maximum_output))
            if len(self.audit_calls) == 1:
                return PlanningAnswer(bad, "stop", 40, 15)
            assert messages[-2] == {"role": "assistant", "content": bad}
            assert messages[1] == self.audit_calls[0][0][1]
            return PlanningAnswer(
                json.dumps(
                    {
                        "findings": [
                            {
                                "finding_index": 0,
                                "rationale": "Not proven.",
                                "status": "insufficient",
                            }
                        ]
                    }
                ),
                "stop",
                60,
                20,
            )

    model = Repair()
    result = ReadOnlyRepositoryPlanner(Source(), model, (artifact("src/Test.java"),)).plan(
        "availability", evidence_rounds=1, verify_claims=True
    )
    check = result["claim_support_assessment"]
    assert check["status"] == "assessed"
    assert check["attempts"][0]["raw_answer"] == bad
    assert check["attempts"][0]["reason"] == "invalid_assessment"
    assert len(check["attempts"]) == 2
    assert check["api_prompt_tokens"] == 100 and check["generated_tokens"] == 35
    assert result["implementation_status"] == "blocked_claim_support"
    assert result["total_api_prompt_tokens"] == result["api_prompt_tokens"] + 100


def test_repair_is_not_generated_when_its_context_exceeds_budget():
    class NoRoom(Judge):
        def count(self, messages):
            return (1001 if any(m["role"] == "assistant" for m in messages) else 10, 1000)

    model = NoRoom(indices=())
    result = assess_claim_support(
        model,
        "availability",
        ReadOnlyPlanProposal.model_validate(plan_proposal()),
        {"S1": {1: Source().read("src/Test.java")}},
        1000,
        100,
    )
    assert not result.available
    assert len(model.audit_calls) == 1
    assert result.record["reason"] == "context_budget_exceeded"
    assert result.record["attempts"][0]["raw_answer"]


def test_exhausted_repair_does_not_accept_duplicate_members():
    class Duplicate(Judge):
        def assess_claims(self, messages, maximum_output):
            self.audit_calls.append(messages)
            return PlanningAnswer(
                '{"findings":[{"finding_index":0,"rationale":"No",'
                '"status":"insufficient","status":"supported"}]}',
                "stop",
                20,
                10,
            )

    model = Duplicate()
    result = assess_claim_support(
        model,
        "availability",
        ReadOnlyPlanProposal.model_validate(plan_proposal()),
        {"S1": {1: Source().read("src/Test.java")}},
        10000,
        100,
    )
    assert not result.available and len(model.audit_calls) == 2
    assert result.record["reason"] == "invalid_assessment"


def test_focused_method_preserves_requested_constants_and_bounded_same_file_dependencies():
    text = "\n".join(
        [
            "export const NO_DATA = '--';",
            "export const DECIMALS = 2;",
            "const unrelated = 99;",
            "function inner(value: number) { return value.toFixed(DECIMALS); }",
            "export function fmtValue(value: number) { return inner(value); }",
        ]
    )
    contents = {"src/format.ts": text}
    provider = TreeSitterPlanningRegions()
    evidence = retrieve_planning_evidence(contents, ("fmtvalue", "no_data"))
    focused = focus_planning_evidence(
        evidence,
        contents,
        ("fmtvalue", "no_data"),
        {path: provider.regions(path, value) for path, value in contents.items()},
    )
    assert set(focused[0].lines()) == {1, 2, 4, 5}
    assert "NO_DATA = '--'" in focused[0].lines()[1]
    assert "DECIMALS = 2" in focused[0].lines()[2]
