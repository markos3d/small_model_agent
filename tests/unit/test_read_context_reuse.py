import json

import pytest

from smc.application.experimental_tool_runner import LoopConfiguration
from smc.application.plan_repository_task import PlanningFailure
from smc.domain.tool_policy import ToolLimits
from tests.unit.test_experimental_tool_runner import MESSAGES, Source, call, completion, runner

PATH = "src/Invoice.java"
LINES = [f"// line {n}: " + "source evidence " * 20 for n in range(1, 9)]


class LongSource(Source):
    def read(self, path):
        self.reads.append(path)
        return "\n".join(LINES)


def context(*, content=None, role="system"):
    return [
        {
            "role": role,
            "content": json.dumps(
                {
                    "format_identity": "experimental_lexical_linked_context_v1",
                    "repository_evidence": [{"path": PATH, "content": content or "\n".join(LINES)}],
                }
            ),
        },
        *MESSAGES,
    ]


def read(identifier="read-1", **kwargs):
    return call("read_file", {"path": PATH, **kwargs}, identifier)


def reuse_loop(responses, **kwargs):
    loop, transport, source = runner(responses, source=kwargs.pop("source", LongSource()), **kwargs)
    loop.configuration = loop.configuration.model_copy(update={"reuse_read_context": True})
    return loop, transport, source


def test_full_initial_context_replaces_duplicate_read_but_retains_exact_raw_evidence():
    loop, transport, source = reuse_loop(
        [completion([read(start_line=3, maximum_lines=3)]), completion(content="Plan")]
    )
    messages = context()
    result = loop.run(messages)
    message = transport.requests[1][1]["messages"][-1]
    payload = json.loads(message["content"])
    assert result["termination"] == "completed"
    assert payload["content_reference"] == {
        "message_index": 1,
        "json_pointer": "/repository_evidence/0/content",
    }
    assert payload["start_line"] == 3 and payload["line_count"] == 3
    assert "lines" not in payload
    assert message["tool_call_id"] == "read-1"
    assert transport.requests[1][1]["messages"][1 : len(messages) + 1] == messages
    event = next(e for e in result["events"] if e["kind"] == "read_context_reused")
    assert event["original_result"]["lines"] == LINES[2:5]
    assert event["tool_call_id"] == "read-1"
    assert source.reads == [PATH]  # Always execute admission/fingerprint checks first.


def test_prior_tool_read_is_reused_without_reference_chains_and_still_counts_calls():
    loop, transport, source = reuse_loop(
        [
            completion([read(maximum_lines=6)]),
            completion([read("read-2", start_line=2, maximum_lines=3)]),
            completion([read("read-3", start_line=3, maximum_lines=2)]),
            completion(content="Plan"),
        ]
    )
    result = loop.run(MESSAGES)
    for _, request, _ in transport.requests[2:]:
        payload = json.loads(request["messages"][-1]["content"])
        ref = payload["content_reference"]
        assert ref == {"message_index": 4, "json_pointer": "/lines", "tool_call_id": "read-1"}
        original = json.loads(request["messages"][ref["message_index"]]["content"])
        start = payload["start_line"] - original["start_line"]
        assert (
            original["lines"][start : start + payload["line_count"]]
            == LINES[payload["start_line"] - 1 : payload["start_line"] - 1 + payload["line_count"]]
        )
    assert result["calls"] == 3 and source.reads == [PATH] * 3


@pytest.mark.parametrize("role", ["user", "assistant"])
def test_model_or_user_text_is_not_a_source_reference(role):
    loop, transport, _ = reuse_loop([completion([read()]), completion(content="Plan")])
    loop.run(context(role=role))
    assert json.loads(transport.requests[1][1]["messages"][-1]["content"])["lines"] == LINES


@pytest.mark.parametrize("content", ["outdated source", "\n".join(LINES[:-1])])
def test_changed_or_partial_initial_content_does_not_replace_fresh_evidence(content):
    loop, transport, _ = reuse_loop([completion([read()]), completion(content="Plan")])
    loop.run(context(content=content))
    assert json.loads(transport.requests[1][1]["messages"][-1]["content"])["lines"] == LINES


def test_partial_overlap_keeps_all_requested_lines():
    loop, transport, _ = reuse_loop(
        [
            completion([read(maximum_lines=3)]),
            completion([read("read-2", start_line=3, maximum_lines=3)]),
            completion(content="Plan"),
        ]
    )
    loop.run(MESSAGES)
    assert json.loads(transport.requests[2][1]["messages"][-1]["content"])["lines"] == LINES[2:5]


def test_reuse_never_bypasses_changed_source_or_governor_output_limit():
    class ChangedSource(LongSource):
        def read(self, path):
            raise PlanningFailure("source_changed")

    for kwargs, reason in (
        ({"source": ChangedSource()}, "source_changed"),
        ({"tool_limits": ToolLimits(max_output_bytes=100)}, "tool_output_limit"),
    ):
        loop, transport, _ = reuse_loop([completion([read()])], **kwargs)
        result = loop.run(context())
        assert result["termination"] == reason
        assert len(transport.requests) == 1
        assert not any(e["kind"] == "read_context_reused" for e in result["events"])


def test_default_runner_keeps_original_read_payload():
    loop, transport, _ = runner(
        [completion([read()]), completion(content="Plan")], source=LongSource()
    )
    result = loop.run(context())
    assert json.loads(transport.requests[1][1]["messages"][-1]["content"])["lines"] == LINES
    assert not any(e["kind"] == "read_context_reused" for e in result["events"])
    assert LoopConfiguration(model="fake-model").reuse_read_context is False


@pytest.mark.parametrize("initial_content", ["not JSON", "[]", '{"format_identity":null}'])
def test_unrecognized_initial_context_keeps_fresh_result(initial_content):
    loop, transport, _ = reuse_loop([completion([read()]), completion(content="Plan")])
    loop.run([{"role": "system", "content": initial_content}, *MESSAGES])
    assert json.loads(transport.requests[1][1]["messages"][-1]["content"])["lines"] == LINES


def test_small_and_empty_reads_are_not_replaced_by_larger_references():
    for start in (1, 100):
        source = Source()
        loop, transport, _ = reuse_loop(
            [completion([read(start_line=start)]), completion(content="Plan")], source=source
        )
        result = loop.run(context(content=source.read(PATH)))
        assert "lines" in json.loads(transport.requests[1][1]["messages"][-1]["content"])
        assert not any(e["kind"] == "read_context_reused" for e in result["events"])


def test_source_change_after_first_read_is_not_hidden_by_a_previous_tool_result():
    class ChangingSource(LongSource):
        def read(self, path):
            if self.reads:
                raise PlanningFailure("source_changed")
            return super().read(path)

    loop, transport, _ = reuse_loop(
        [completion([read()]), completion([read("read-2")])], source=ChangingSource()
    )
    result = loop.run(MESSAGES)
    assert result["termination"] == "source_changed"
    assert len(transport.requests) == 2 and result["calls"] == 2
    assert not any(e["kind"] == "read_context_reused" for e in result["events"])
