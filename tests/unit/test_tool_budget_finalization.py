import json

import pytest

from smc.application.experimental_tool_runner import BUDGET_PREFIX, LoopLimits, encode
from smc.application.plan_repository_task import PlanningFailure
from smc.domain.tool_policy import ToolLimits
from tests.unit.test_experimental_tool_runner import MESSAGES, Source, call, completion, runner


@pytest.mark.parametrize(
    "limits,tool_limits",
    [
        (LoopLimits(max_steps=2), None),
        (None, ToolLimits(max_total_calls=1)),
        (None, ToolLimits(max_same_tool_calls=1)),
    ],
)
def test_budget_boundary_reserves_answer_without_another_tool_call(limits, tool_limits):
    loop, transport, source = runner(
        [completion([call()]), completion(content="Evidence: src/Invoice.java:1.")],
        limits=limits,
        tool_limits=tool_limits,
    )
    result = loop.run(MESSAGES)
    assert result["termination"] == "completed"
    assert result["answer"] == "Evidence: src/Invoice.java:1."
    assert len(transport.requests) == 2
    assert transport.requests[-1][1]["tool_choice"] == "none"
    assert len(source.reads) == result["calls"] == 1


@pytest.mark.parametrize("budget", ["max_total_calls", "max_same_tool_calls"])
def test_batch_over_budget_closes_every_id_and_delivers_last_evidence(budget):
    loop, transport, source = runner(
        [
            completion([call(identifier="one"), call(identifier="two"), call(identifier="three")]),
            completion(content="Answer with the available evidence only."),
        ],
        tool_limits=ToolLimits(**{budget: 1}),
    )
    result = loop.run(MESSAGES)
    assert result["termination"] == "completed"
    assert result["calls"] == len(source.reads) == 1
    messages = transport.requests[-1][1]["messages"]
    results = [m for m in messages if m["role"] == "tool"]
    assert [m["tool_call_id"] for m in results] == ["one", "two", "three"]
    assert "matches" in json.loads(results[0]["content"])
    assert all(json.loads(m["content"])["executed"] is False for m in results[1:])
    assert len(result["tool_traces"]) == 1


def test_one_step_is_answer_only_and_frozen_initial_body_is_exact():
    loop, transport, source = runner(
        [completion(content="Limited to the initial evidence.")], limits=LoopLimits(max_steps=1)
    )
    request = loop.initial_request(MESSAGES)
    assert loop.initial_request(request["messages"]) == request
    body = json.dumps(request, indent=2)
    result = loop.run(MESSAGES, initial_body=body)
    assert result["termination"] == "completed" and result["steps"] == 1
    assert transport.requests[0][1]["tool_choice"] == "none"
    assert next(e["body"] for e in result["events"] if e["kind"] == "request") == body
    assert not source.reads and not result["calls"]


def test_final_request_cannot_execute_tools_even_if_model_ignores_none():
    loop, transport, source = runner(
        [completion([call()]), completion([call(identifier="forbidden")])],
        limits=LoopLimits(max_steps=2),
    )
    result = loop.run(MESSAGES)
    assert result["termination"] == "tools_disabled"
    assert result["answer"] is None
    assert len(transport.requests) == 2 and len(source.reads) == 1


@pytest.mark.parametrize(
    "bad_call,expected",
    [
        (call("Bash", {"command": "anything"}, "bad"), "tool_not_allowed"),
        (call("read_file", {"path": True}, "bad"), "invalid_arguments"),
    ],
)
def test_budget_does_not_reclassify_invalid_skipped_tail(bad_call, expected):
    loop, transport, source = runner(
        [completion([call(), bad_call]), completion(content="Must not be requested")],
        tool_limits=ToolLimits(max_total_calls=1),
    )
    result = loop.run(MESSAGES)
    assert result["termination"] == expected and result["answer"] is None
    assert len(transport.requests) == len(source.reads) == 1


@pytest.mark.parametrize("failure", ["source_changed", "source_unavailable"])
def test_source_failure_at_last_allowed_call_stays_terminal(failure):
    class BrokenSource(Source):
        def read(self, path):
            raise PlanningFailure(failure)

    loop, transport, _ = runner(
        [completion([call("read_file", {"path": "src/Invoice.java"})])],
        source=BrokenSource(),
        tool_limits=ToolLimits(max_total_calls=1),
    )
    result = loop.run(MESSAGES)
    assert result["termination"] == failure and result["answer"] is None
    assert len(transport.requests) == 1


def test_budget_notice_tracks_actual_calls_and_preserves_evidence():
    loop, transport, _ = runner(
        [completion([call()]), completion(content="Final answer")],
        tool_limits=ToolLimits(max_total_calls=1),
    )
    result = loop.run(MESSAGES)
    initial = transport.requests[0][1]["messages"][0]["content"]
    final = transport.requests[1][1]["messages"][0]["content"]
    assert initial.startswith(BUDGET_PREFIX) and final.startswith(BUDGET_PREFIX)
    assert '"tool_calls_remaining":1' in initial
    assert '"tool_calls_remaining":0' in final
    assert '"model_requests_remaining":7' in final
    assert '"search_code":7' in final
    assert result["initial_request"]["messages"][0]["content"] == initial
    assert transport.requests[1][1]["messages"][1:3] == MESSAGES


@pytest.mark.parametrize("kind", ["context", "cumulative", "tokens", "time"])
def test_finalization_never_bypasses_hard_resource_limits(kind):
    now = [0]
    loop, transport, _ = runner(
        [completion([call()]), completion(content="Answer")],
        tool_limits=ToolLimits(max_total_calls=1),
        clock=lambda: now[0],
    )
    initial_size = len(encode(loop.initial_request(MESSAGES)).encode())
    if kind in ("context", "cumulative"):
        key = "max_context_bytes" if kind == "context" else "max_total_request_bytes"
        limits = LoopLimits(**{key: initial_size + 1})
        expected = "context_byte_limit" if kind == "context" else "total_request_byte_limit"
    elif kind == "tokens":
        limits = LoopLimits(max_total_api_tokens=40)
        expected = "api_token_limit"
    else:
        limits = LoopLimits(max_duration_seconds=1)
        expected = "time_limit"
    loop.configuration = loop.configuration.model_copy(update={"limits": limits})

    def record(event):
        if kind == "time" and event["kind"] == "tool_result":
            now[0] = 2

    result = loop.run(MESSAGES, record=record)
    assert result["termination"] == expected and result["answer"] is None
    assert len(transport.requests) == 1


@pytest.mark.parametrize("boundary", ["steps", "total", "same_tool"])
def test_default_limits_allow_final_answer_at_exact_boundary(boundary):
    if boundary == "steps":
        responses = [
            completion([call(arguments={"query": str(i)}, identifier=str(i))]) for i in range(7)
        ]
        expected_calls, expected_steps = 7, 8
    elif boundary == "same_tool":
        responses = [
            completion([call(arguments={"query": str(i)}, identifier=str(i)) for i in range(9)])
        ]
        expected_calls, expected_steps = 8, 2
    else:
        calls = []
        for i in range(7):
            calls.extend(
                [
                    call(arguments={"query": str(i)}, identifier=f"search-{i}"),
                    call("find_files", {"pattern": f"*{i}*"}, f"files-{i}"),
                    call(
                        "read_file", {"path": "src/Invoice.java", "start_line": i + 1}, f"read-{i}"
                    ),
                ]
            )
        responses = [completion(calls)]
        expected_calls, expected_steps = 20, 2
    responses.append(completion(content="Bounded answer; missing evidence remains unknown."))
    loop, transport, _ = runner(responses)
    result = loop.run(MESSAGES)
    assert result["termination"] == "completed"
    assert result["steps"] == expected_steps and result["calls"] == expected_calls
    assert len(result["tool_traces"]) == expected_calls
    final = transport.requests[-1][1]
    assert final["tool_choice"] == "none"
    requested_ids = [
        c["id"]
        for m in final["messages"]
        if m["role"] == "assistant"
        for c in m.get("tool_calls", [])
    ]
    returned_ids = [m["tool_call_id"] for m in final["messages"] if m["role"] == "tool"]
    assert requested_ids == returned_ids
    request_events = [e for e in result["events"] if e["kind"] == "request"]
    assert result["total_request_bytes"] == sum(len(e["body"].encode()) for e in request_events)
    assert result["total_api_tokens"] == 40 * expected_steps


def test_mixed_batch_skips_tail_without_executing_another_available_tool():
    loop, transport, source = runner(
        [
            completion(
                [
                    call(identifier="one"),
                    call(identifier="exhausted"),
                    call("read_file", {"path": "src/Invoice.java"}, "tail"),
                ]
            ),
            completion(content="Answer"),
        ],
        tool_limits=ToolLimits(max_same_tool_calls=1),
    )
    result = loop.run(MESSAGES)
    assert result["termination"] == "completed" and result["calls"] == 1
    assert len(source.reads) == 1
    skipped = [e for e in result["events"] if e["kind"] == "tool_call_skipped"]
    assert [e["call"]["id"] for e in skipped] == ["exhausted", "tail"]
    assert transport.requests[-1][1]["tool_choice"] == "none"


@pytest.mark.parametrize(
    "response,expected",
    [
        (TimeoutError("private"), "transport_failed"),
        (completion(content="incomplete", reason="length"), "output_limit"),
        (completion(content="<tool_call>read</tool_call>"), "unsupported_textual_tool_protocol"),
        (completion(content=""), "unsupported_protocol"),
    ],
)
def test_failed_final_response_is_not_a_success_or_retried(response, expected):
    loop, transport, _ = runner(
        [completion([call()]), response], tool_limits=ToolLimits(max_total_calls=1)
    )
    result = loop.run(MESSAGES)
    assert result["termination"] == expected and result["answer"] is None
    assert len(transport.requests) == 2 and result["calls"] == 1
