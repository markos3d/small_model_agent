import copy
import json

import pytest

from scripts.evaluate_pilot_answers import CRITERIA, collect, prepare, report, validate


@pytest.fixture
def pilot(tmp_path):
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    task = {"task_id": "task", "prompt": "Inspect code", "repository_version": "a" * 40}
    (bundle / "suite.json").write_text(json.dumps({"suite_id": "suite", "tasks": [task]}))
    for run_id, baseline, result in (
        ("first", "agents_md", {"outcome": "succeeded", "output_text": "exact č answer"}),
        ("second", "agents_md", {"outcome": "succeeded", "output_text": "exact č answer"}),
        ("first", "user_prompt_only", {"outcome": "failed", "reason": "runner_exception"}),
    ):
        folder = bundle / f"{baseline}-{run_id}"
        folder.mkdir()
        sheet = {
            "suite_id": "suite",
            "baseline_identity": baseline,
            "run_id": run_id,
            "task_scoring_items": [
                {
                    "trace_identity": {"run_id": run_id, "task_id": "task"},
                    "task": task,
                    "invocation_result": result,
                    "scores": {"task_understanding": None},
                }
            ],
        }
        (folder / "sheet.json").write_text(json.dumps(sheet), encoding="utf-8")
    protocol = tmp_path / "protocol.md"
    protocol.write_text("Frozen criteria", encoding="utf-8")
    output = tmp_path / "prepared"
    prepare(bundle, protocol, output)
    assessment = json.loads((output / "assessment-template.json").read_bytes())
    assessment.update(
        evaluator="test evaluator",
        prior_exposure="retrospective",
        limitations=["not human scoring"],
        evidence={"source": {"description": "fixture evidence"}},
    )
    for item in assessment["assessments"]:
        if item["scores"] is not None:
            item["scores"] = dict.fromkeys(CRITERIA, 3)
            item["rationale"] = dict.fromkeys(CRITERIA, "Supported by fixture evidence")
        item["confidence"] = "high"
        item["evidence_ids"] = ["source"]
    return bundle, protocol, output, assessment


def test_preparation_hides_labels_and_groups_only_exact_task_answers(pilot):
    bundle, _, output, _ = pilot
    cases, lineage, _ = collect(bundle)
    assert len(cases) == 2
    assert sorted(len(items) for items in lineage.values()) == [1, 2]
    packet = (output / "packet.json").read_text(encoding="utf-8")
    assert "exact č answer" in packet
    assert "agents_md" not in packet and "user_prompt_only" not in packet
    assert "baseline" not in packet and "run_id" not in packet


def test_report_keeps_timeouts_null_and_preserves_human_sheets(pilot, tmp_path):
    bundle, protocol, output, assessment = pilot
    originals = {path: path.read_bytes() for path in bundle.glob("*/sheet.json")}
    source = tmp_path / "assessment.json"
    source.write_text(json.dumps(assessment), encoding="utf-8")
    result = tmp_path / "result.json"
    report(bundle, protocol, source, result)
    document = json.loads(result.read_bytes())
    assert document["evaluation_kind"] == "ai_assessment"
    assert document["attempts"] == 3
    assert document["distinct_answers"] == 1
    assert document["missing_attempts"] == 1
    assert {row["total"] for row in document["results"]} == {None, 15}
    assert all(path.read_bytes() == data for path, data in originals.items())
    with pytest.raises(FileExistsError):
        report(bundle, protocol, source, result)
    with pytest.raises(FileExistsError):
        prepare(bundle, protocol, output)


@pytest.mark.parametrize("score", [True, -1, 5, 2.5, "3", None])
def test_invalid_scores_cannot_be_reported(pilot, score):
    bundle, protocol, _, assessment = pilot
    item = next(item for item in assessment["assessments"] if item["scores"] is not None)
    item["scores"]["correctness"] = score
    with pytest.raises(ValueError, match="strict integers"):
        validate(bundle, protocol, assessment)


def test_missing_answer_cannot_receive_quality_score(pilot):
    bundle, protocol, _, assessment = pilot
    item = next(item for item in assessment["assessments"] if item["scores"] is None)
    item["scores"] = dict.fromkeys(CRITERIA, 0)
    with pytest.raises(ValueError, match="remain unscored"):
        validate(bundle, protocol, assessment)


def test_invented_answer_quote_is_rejected(pilot):
    bundle, protocol, _, assessment = pilot
    item = next(item for item in assessment["assessments"] if item["scores"] is not None)
    item["answer_quotes"] = ["the model never said this"]
    with pytest.raises(ValueError, match="verbatim"):
        validate(bundle, protocol, assessment)


@pytest.mark.parametrize("change", ["protocol", "answer", "human_score"])
def test_changed_sources_invalidate_existing_judgments(pilot, change):
    bundle, protocol, _, assessment = pilot
    if change == "protocol":
        protocol.write_text("Changed criteria")
    else:
        path = bundle / "agents_md-first" / "sheet.json"
        sheet = json.loads(path.read_bytes())
        item = sheet["task_scoring_items"][0]
        if change == "answer":
            item["invocation_result"]["output_text"] = "changed answer"
        else:
            item["scores"]["task_understanding"] = 4
        path.write_text(json.dumps(sheet))
    with pytest.raises(ValueError, match="binding differs"):
        validate(bundle, protocol, assessment)


def test_same_text_for_different_tasks_is_not_one_quality_observation(pilot):
    bundle, _, _, _ = pilot
    suite = json.loads((bundle / "suite.json").read_bytes())
    suite["tasks"].append({**suite["tasks"][0], "task_id": "different-task"})
    (bundle / "suite.json").write_text(json.dumps(suite))
    for path in bundle.glob("*/sheet.json"):
        sheet = json.loads(path.read_bytes())
        item = copy.deepcopy(sheet["task_scoring_items"][0])
        item["trace_identity"]["task_id"] = "different-task"
        sheet["task_scoring_items"].append(item)
        path.write_text(json.dumps(sheet))
    cases, _, _ = collect(bundle)
    assert len(cases) == 4


@pytest.mark.parametrize("change", ["missing", "duplicate", "unknown_evidence", "no_reason"])
def test_incomplete_or_disconnected_judgments_are_rejected(pilot, change):
    bundle, protocol, _, assessment = pilot
    if change == "missing":
        assessment["assessments"].pop()
    elif change == "duplicate":
        assessment["assessments"].append(assessment["assessments"][0])
    elif change == "unknown_evidence":
        assessment["assessments"][0]["evidence_ids"] = ["unknown"]
    else:
        item = next(item for item in assessment["assessments"] if item["scores"] is not None)
        item["rationale"]["correctness"] = ""
    with pytest.raises(ValueError):
        validate(bundle, protocol, assessment)


def test_mixed_suite_tasks_and_duplicate_run_coordinates_are_rejected(pilot):
    bundle, _, _, _ = pilot
    path = bundle / "agents_md-first" / "sheet.json"
    sheet = json.loads(path.read_bytes())
    sheet["task_scoring_items"][0]["task"]["prompt"] = "different task"
    path.write_text(json.dumps(sheet))
    with pytest.raises(ValueError, match="does not match"):
        collect(bundle)
    sheet["task_scoring_items"][0]["task"]["prompt"] = "Inspect code"
    sheet["run_id"] = "second"
    sheet["task_scoring_items"][0]["trace_identity"]["run_id"] = "second"
    path.write_text(json.dumps(sheet))
    with pytest.raises(ValueError, match="duplicate"):
        collect(bundle)
