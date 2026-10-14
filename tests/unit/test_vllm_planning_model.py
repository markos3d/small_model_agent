import copy
import io
import json
import urllib.error

import pytest

from smc.adapters.runners.vllm_planning_model import VllmPlanningModel
from smc.application.plan_repository_task import PlanningFailure
from smc.application.validate_planning_answer import validate_planning_answer

MODEL = "unsloth/Qwen3.8-27B-NVFP4"
MESSAGES = [
    {"role": "system", "content": "Repository instructions"},
    {"role": "user", "content": "Availability source čćšđž"},
]


def _response():
    return {
        "model": MODEL,
        "choices": [
            {
                "message": {"content": "Predlog implementacije.", "tool_calls": []},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 20, "completion_tokens": 8, "total_tokens": 28},
    }


def test_qwen38_tokenization_and_generation_use_same_messages_and_thinking(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10)
    calls = []

    def post(path, body):
        calls.append((path, body))
        return {"count": 20, "max_model_len": 131072} if path == "/tokenize" else _response()

    monkeypatch.setattr(model, "_post", post)
    assert model.count(MESSAGES) == (20, 131072)
    answer = model.answer(MESSAGES, 100)
    assert answer.text == "Predlog implementacije."
    assert answer.generated_tokens == 8
    for _, body in calls:
        assert body["model"] == MODEL
        assert body["messages"] is MESSAGES
        assert body["chat_template_kwargs"] == {"enable_thinking": True}
    assert calls[1][1]["max_tokens"] == 100
    assert calls[1][1]["stream"] is False
    assert "response_format" not in calls[0][1]
    assert calls[1][1]["response_format"]["type"] == "json_schema"
    assert calls[1][1]["response_format"]["json_schema"]["name"] == "grounded_plan_v1"
    schema = calls[1][1]["response_format"]["json_schema"]["schema"]
    assert "pattern" not in schema["properties"]["recommendation"]
    assert "pattern" not in schema["$defs"]["PlanCitation"]["properties"]["quote"]


@pytest.mark.parametrize("count,maximum", [(True, 100), (-1, 100), (1, 0), ("20", 100), (20, None)])
def test_invalid_tokenizer_counts_are_rejected(monkeypatch, count, maximum):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10)
    monkeypatch.setattr(model, "_post", lambda *args: {"count": count, "max_model_len": maximum})
    with pytest.raises(ValueError):
        model.count(MESSAGES)


@pytest.mark.parametrize(
    "mutation",
    [
        lambda v: v.update(model="different-model"),
        lambda v: v.update(choices=[]),
        lambda v: v["choices"][0].update(message=None),
        lambda v: v["choices"][0]["message"].update(content=""),
        lambda v: v["choices"][0]["message"].update(tool_calls=[{"name": "shell"}]),
        lambda v: v["choices"][0].update(finish_reason="tool_calls"),
        lambda v: v["usage"].update(total_tokens=999),
        lambda v: v["usage"].update(completion_tokens=True),
        lambda v: v["usage"].update(completion_tokens=101, total_tokens=121),
    ],
)
def test_invalid_completions_do_not_become_plans(monkeypatch, mutation):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10)
    value = copy.deepcopy(_response())
    mutation(value)
    monkeypatch.setattr(model, "_post", lambda *args: value)
    with pytest.raises(ValueError):
        model.answer(MESSAGES, 100)


def test_network_failure_has_a_closed_reason(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10)

    def fail(*args, **kwargs):
        raise urllib.error.URLError("private transport detail")

    monkeypatch.setattr(model._opener, "open", fail)
    with pytest.raises(PlanningFailure) as error:
        model.count(MESSAGES)
    assert str(error.value) == "server_unavailable"


@pytest.mark.parametrize(
    "status,reason",
    [
        (400, "server_rejected"),
        (401, "server_rejected"),
        (503, "server_busy"),
        (429, "server_busy"),
    ],
)
def test_http_errors_are_classified_without_leaking_response_body(monkeypatch, status, reason):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10)

    def fail(*args, **kwargs):
        raise urllib.error.HTTPError(
            "http://localhost:8080", status, "private", {}, io.BytesIO(b"secret")
        )

    monkeypatch.setattr(model._opener, "open", fail)
    with pytest.raises(PlanningFailure) as failure:
        model.count(MESSAGES)
    assert failure.value.reason == reason
    assert model.transport_events == [
        {"path": "/tokenize", "attempt": 1, "outcome": reason, "http_status": status}
    ]
    assert "secret" not in str(failure.value)
    assert list(failure.value.transport_events) == model.transport_events


def test_transient_error_retries_identical_request_and_retains_attempts(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10, retry_attempts=1)
    requests = []

    class Response(io.BytesIO):
        pass

    def open_request(request, **kwargs):
        requests.append(request.data)
        if len(requests) == 1:
            raise urllib.error.HTTPError(request.full_url, 503, "busy", {}, None)
        return Response(json.dumps({"count": 20, "max_model_len": 100}).encode())

    monkeypatch.setattr(model._opener, "open", open_request)
    monkeypatch.setattr("smc.adapters.runners.vllm_planning_model.time.sleep", lambda delay: None)
    assert model.count(MESSAGES) == (20, 100)
    assert len(requests) == 2 and requests[0] == requests[1]
    assert [item["outcome"] for item in model.transport_events] == ["server_busy", "ok"]


def test_bad_request_is_not_retried_and_timeouts_are_distinct(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10, retry_attempts=2)
    calls = []

    def fail(*args, **kwargs):
        calls.append(1)
        raise urllib.error.HTTPError("http://localhost:8080", 400, "bad", {}, None)

    monkeypatch.setattr(model._opener, "open", fail)
    with pytest.raises(PlanningFailure, match="server_rejected"):
        model.count(MESSAGES)
    assert len(calls) == 1

    def timeout(*args, **kwargs):
        raise urllib.error.URLError(TimeoutError("private detail"))

    model._retries = 0
    monkeypatch.setattr(model._opener, "open", timeout)
    with pytest.raises(PlanningFailure, match="server_timeout"):
        model.count(MESSAGES)


def test_retry_deadline_is_shared_across_attempts(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 1, retry_attempts=2)
    clock = iter([0.0, 0.0, 1.1, 1.1])
    monkeypatch.setattr(
        "smc.adapters.runners.vllm_planning_model.time.monotonic", lambda: next(clock)
    )
    monkeypatch.setattr("smc.adapters.runners.vllm_planning_model.time.sleep", lambda delay: None)
    calls = []

    def fail(*args, **kwargs):
        calls.append(1)
        raise urllib.error.URLError("down")

    monkeypatch.setattr(model._opener, "open", fail)
    with pytest.raises(PlanningFailure, match="server_timeout"):
        model.count(MESSAGES)
    assert len(calls) == 1


def test_reasoning_only_length_response_is_incomplete_not_invalid(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10)
    value = _response()
    value["choices"][0]["message"].update(content=None, reasoning="private model reasoning")
    value["choices"][0]["finish_reason"] = "length"
    monkeypatch.setattr(model, "_post", lambda *args: value)
    answer = model.answer(MESSAGES, 100)
    assert answer.text == ""
    assert answer.finish_reason == "length"
    assert answer.generated_tokens == 8
    assert "reasoning" not in repr(answer)


def test_no_thinking_mode_is_used_for_tokenization_and_generation(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10, enable_thinking=False)
    calls = []

    def post(path, body):
        calls.append(body)
        return {"count": 20, "max_model_len": 131072} if path == "/tokenize" else _response()

    monkeypatch.setattr(model, "_post", post)
    model.count(MESSAGES)
    model.answer(MESSAGES, 100)
    assert all(body["chat_template_kwargs"] == {"enable_thinking": False} for body in calls)


def test_grounded_generation_only_offers_exact_source_line_quote_combinations(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10, False)
    sources = {
        "S1": {4: "  <input [value]=\"čas\" (change)='submit($event)' />", 8: "  "},
        "S2": {19: "return failed ? null : [];", 20: "x" * 5000},
    }
    original = copy.deepcopy(sources)
    calls = []
    monkeypatch.setattr(model, "_post", lambda path, value: calls.append(value) or _response())
    model.grounded_answer(MESSAGES, 100, sources)
    schema = calls[0]["response_format"]["json_schema"]["schema"]
    choices = schema["$defs"]["PlanCitation"]["enum"]
    assert len(choices) == 3
    assert {choice["source_id"] for choice in choices} == {"S1", "S2"}
    assert sources == original
    for choice in choices:
        proposal = {
            "format_identity": "grounded_plan_v1",
            "findings": [{"claim": "This line is supplied as evidence.", "citations": [choice]}],
            "hypotheses": [],
            "missing_evidence": [],
            "recommendation": "Inspect before making changes.",
            "implementation_steps": [],
            "regression_scenarios": [],
        }
        assert validate_planning_answer(json.dumps(proposal), sources).status == "valid"
    assert max(len(choice["quote"]) for choice in choices) == 4000
    assert calls[0]["messages"] is MESSAGES


def test_blank_sources_allow_evidence_gaps_but_no_findings(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10)
    calls = []
    monkeypatch.setattr(model, "_post", lambda path, value: calls.append(value) or _response())
    model.grounded_answer(MESSAGES, 100, {"S1": {1: "  "}})
    schema = calls[0]["response_format"]["json_schema"]["schema"]
    assert all(branch["properties"]["findings"]["maxItems"] == 0 for branch in schema["anyOf"])
    assert all("missing_evidence" in branch["properties"] for branch in schema["anyOf"])


def test_missing_evidence_schema_branch_blocks_implementation_steps(monkeypatch):
    model = VllmPlanningModel("http://localhost:8080", MODEL, 10)
    calls = []
    monkeypatch.setattr(model, "_post", lambda path, value: calls.append(value) or _response())
    model.grounded_answer(MESSAGES, 100, {"S1": {1: "return null;"}})
    resolved, unresolved = calls[0]["response_format"]["json_schema"]["schema"]["anyOf"]
    assert resolved["properties"]["missing_evidence"]["maxItems"] == 0
    assert unresolved["properties"]["missing_evidence"]["minItems"] == 1
    assert unresolved["properties"]["implementation_steps"]["maxItems"] == 0
    assert "source_id" not in unresolved["properties"]
