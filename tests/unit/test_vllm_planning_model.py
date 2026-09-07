import copy
import urllib.error

import pytest

from smc.adapters.runners.vllm_planning_model import VllmPlanningModel
from smc.application.plan_repository_task import PlanningFailure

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
