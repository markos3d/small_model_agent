import pytest
from pydantic import BaseModel, ConfigDict

from smc.application.tool_governor import ToolDefinition, ToolGovernor, ToolPolicyFailure
from smc.domain.tool_policy import READ_PHASES, ToolLimits, ToolPhase


class Query(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    path: str


def definition(name="read_file", phases=READ_PHASES, handler=lambda query: {"lines": [query.path]}):
    return ToolDefinition(name, "Read indexed source.", phases, Query, handler)


def test_visibility_and_invocation_share_the_same_phase_policy():
    calls = []
    governor = ToolGovernor(
        (
            definition(),
            definition(
                "apply_patch",
                frozenset({ToolPhase.EXECUTE}),
                lambda query: calls.append(query) or {},
            ),
        )
    )
    assert [item["name"] for item in governor.visible_tools()] == ["read_file"]
    with pytest.raises(ToolPolicyFailure, match="tool_not_allowed"):
        governor.call("apply_patch", {"path": "src/a.py"})
    assert calls == []
    governor.transition(ToolPhase.PLAN)
    assert [item["name"] for item in governor.visible_tools()] == ["read_file"]


def test_identical_calls_stop_and_trace_no_raw_arguments_or_results():
    governor = ToolGovernor((definition(),))
    for _ in range(2):
        governor.call("read_file", {"path": "private-source"})
    with pytest.raises(ToolPolicyFailure, match="identical_call_limit"):
        governor.call("read_file", {"path": "private-source"})
    assert "private-source" not in str(governor.traces)
    with pytest.raises(ToolPolicyFailure, match="identical_call_limit"):
        governor.call("read_file", {"path": "different"})


def test_alternating_unchanged_results_stop_the_loop():
    governor = ToolGovernor((definition(),))
    for path in ("a", "b", "a"):
        governor.call("read_file", {"path": path})
    with pytest.raises(ToolPolicyFailure, match="alternating_loop"):
        governor.call("read_file", {"path": "b"})


@pytest.mark.parametrize(
    "limits,reason",
    [
        (ToolLimits(max_total_calls=1), "total_call_limit"),
        (ToolLimits(max_same_tool_calls=1), "same_tool_call_limit"),
    ],
)
def test_limits_stop_before_running_another_handler(limits, reason):
    calls = []
    governor = ToolGovernor(
        (definition(handler=lambda query: calls.append(query.path) or {}),), limits=limits
    )
    governor.call("read_file", {"path": "a"})
    with pytest.raises(ToolPolicyFailure, match=reason):
        governor.call("read_file", {"path": "b"})
    assert calls == ["a"]


def test_failure_budget_and_output_budget_are_closed():
    def fail(query):
        raise RuntimeError("private transport details")

    governor = ToolGovernor((definition(handler=fail),), limits=ToolLimits(max_failed_calls=1))
    with pytest.raises(ToolPolicyFailure, match="tool_failed"):
        governor.call("read_file", {"path": "a"})
    with pytest.raises(ToolPolicyFailure, match="failed_call_limit"):
        governor.call("read_file", {"path": "b"})
    assert "private transport details" not in str(governor.traces)
    governor = ToolGovernor((definition(),), limits=ToolLimits(max_output_bytes=1))
    with pytest.raises(ToolPolicyFailure, match="tool_output_limit"):
        governor.call("read_file", {"path": "a"})


def test_phase_timeout_uses_injected_monotonic_clock():
    now = [0]
    governor = ToolGovernor((definition(),), clock=lambda: now[0])
    now[0] = 181
    with pytest.raises(ToolPolicyFailure, match="phase_timeout"):
        governor.call("read_file", {"path": "a"})


def test_invalid_arguments_are_rejected_before_handler():
    governor = ToolGovernor((definition(),))
    with pytest.raises(ToolPolicyFailure, match="invalid_arguments"):
        governor.call("read_file", {"path": True})


def test_budget_inspection_and_validation_do_not_consume_or_reset_limits():
    calls = []
    governor = ToolGovernor(
        (definition(handler=lambda query: calls.append(query.path) or {}),),
        limits=ToolLimits(max_total_calls=1),
    )
    assert governor.remaining_calls() == (1, {"read_file": 8})
    governor.validate_call("read_file", {"path": "a"})
    with pytest.raises(ToolPolicyFailure, match="invalid_arguments"):
        governor.validate_call("read_file", {"path": True})
    with pytest.raises(ToolPolicyFailure, match="tool_not_allowed"):
        governor.validate_call("Bash", {"path": "a"})
    assert governor.remaining_calls() == (1, {"read_file": 8})
    assert not calls and not governor.traces
    governor.call("read_file", {"path": "a"})
    assert governor.remaining_calls() == (0, {"read_file": 7})
    governor.validate_call("read_file", {"path": "b"})
    with pytest.raises(ToolPolicyFailure, match="total_call_limit"):
        governor.call("read_file", {"path": "b"})
    assert calls == ["a"]
