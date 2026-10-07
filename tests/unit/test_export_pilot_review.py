import json

import pytest

from scripts.export_pilot_review import answer_flags, export_review


def write_fixture(tmp_path, text):
    run = tmp_path / "run"
    run.mkdir()
    identity = {"baseline_identity": "agents_md", "run_id": "pilot", "suite_id": "suite"}
    item = {
        "trace_identity": {"run_id": "pilot", "task_id": "task"},
        "task": {"prompt": "Inspect <thing>", "repository_version": "a" * 40},
        "invocation_result": {"outcome": "succeeded", "output_text": text},
        "scores": {"task_understanding": None},
    }
    sheet = {**identity, "task_scoring_items": [item]}
    metrics = {
        "report": {
            **identity,
            "tasks": [
                {
                    "task_id": "task",
                    "termination": {"availability": "available", "finish_reason": "stop"},
                }
            ],
        }
    }
    (run / "sheet.json").write_text(json.dumps(sheet), encoding="utf-8")
    (run / "metrics.json").write_text(json.dumps(metrics), encoding="utf-8")
    return run


def test_http_success_with_tool_markup_is_flagged_without_assigning_quality_score():
    result = {"outcome": "succeeded", "output_text": "<tool_call>Grep</tool_call>"}
    assert answer_flags(result, "stop") == ["tool_call_markup_present"]
    assert "scores" not in result


def test_failed_and_length_limited_answers_remain_distinct():
    assert answer_flags({"outcome": "failed"}, None) == ["invocation_failed", "answer_missing"]
    assert answer_flags({"outcome": "succeeded", "output_text": "partial"}, "length") == [
        "generation_length_limit"
    ]


def test_export_escapes_model_html_preserves_unicode_and_leaves_human_fields_blank(tmp_path):
    text = '<script>alert("model")</script>\n<tool_call>čćž →</tool_call>\n```'
    run = write_fixture(tmp_path, text)
    original = (run / "sheet.json").read_bytes()
    output = tmp_path / "review"
    export_review(tmp_path, output)
    page = (output / "index.html").read_text(encoding="utf-8")
    assert "<script>" not in page
    assert "&lt;script&gt;" in page
    rows = json.loads((output / "answers.json").read_bytes())
    assert rows[0]["output_text"] == text
    assert rows[0]["flags"] == ["tool_call_markup_present"]
    notes = json.loads((output / "human-notes.json").read_bytes())
    assert notes[0]["correction_active_seconds"] is None
    assert notes[0]["reviewer"] is None
    assert (run / "sheet.json").read_bytes() == original
    with pytest.raises(FileExistsError):
        export_review(tmp_path, output)
    assert (run / "sheet.json").read_bytes() == original


@pytest.mark.parametrize("key", ["run_id", "baseline_identity", "suite_id"])
def test_mismatched_metrics_cannot_be_presented_as_one_review(tmp_path, key):
    run = write_fixture(tmp_path, "answer")
    path = run / "metrics.json"
    metrics = json.loads(path.read_bytes())
    metrics["report"][key] = "different"
    path.write_text(json.dumps(metrics))
    with pytest.raises(ValueError, match="different runs"):
        export_review(tmp_path, tmp_path / "review")
    assert not (tmp_path / "review").exists()


def test_missing_metrics_task_refuses_export(tmp_path):
    run = write_fixture(tmp_path, "answer")
    path = run / "metrics.json"
    metrics = json.loads(path.read_bytes())
    metrics["report"]["tasks"] = []
    path.write_text(json.dumps(metrics))
    with pytest.raises(ValueError, match="different tasks"):
        export_review(tmp_path, tmp_path / "review")
