"""Offline candidate evidence must distinguish skipped calls and reject input drift."""

import copy
import importlib
import json
from pathlib import Path

import pytest

from smc.application.experimental_tool_runner import GUIDANCE, LoopLimits
from smc.domain.tool_policy import ToolLimits
from tests.unit.test_experimental_tool_runner import MESSAGES, call, completion, runner


@pytest.fixture
def evidence_modules(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[2] / "scripts"))
    return (
        importlib.import_module("audit_tool_trace"),
        importlib.import_module("prepare_budget_quality_candidate"),
    )


def sample_trace(final_response=None):
    loop, _, _ = runner(
        [
            completion([call(identifier="first")]),
            completion(
                [
                    call(arguments={"query": "different"}, identifier="last"),
                    call(identifier="skipped"),
                    call("read_file", {"path": "src/Invoice.java"}, "tail"),
                ]
            ),
            final_response or completion(content="Evidence based final answer"),
        ],
        tool_limits=ToolLimits(max_same_tool_calls=2),
    )
    return loop.run(MESSAGES)


@pytest.mark.parametrize("failure", [False, True])
def test_audit_actual_trace_preserves_all_results_and_counts_skips(evidence_modules, failure):
    audit, _ = evidence_modules
    result = sample_trace(TimeoutError() if failure else None)
    report = audit.audit(result)
    assert report["governor_attempts"] == report["governor_successes"] == 2
    assert report["skipped_calls"] == 2 and report["tool_results"] == 4
    assert report["model_requests"] == 3 and report["finalization_requests_sent"] == 1
    assert report["termination"] == ("transport_failed" if failure else "completed")


@pytest.mark.parametrize("tamper", ["calls", "trace", "skipped", "missing", "altered", "choice"])
def test_audit_rejects_accounting_and_delivery_corruption(evidence_modules, tamper):
    audit, _ = evidence_modules
    result = sample_trace()
    if tamper == "calls":
        result["calls"] += 2
    elif tamper == "trace":
        result["tool_traces"].append(result["tool_traces"][0])
    elif tamper == "skipped":
        next(
            e
            for e in result["events"]
            if e["kind"] == "tool_result" and e["governor_trace"] is None
        )["governor_trace"] = result["tool_traces"][0]
    else:
        event = [e for e in result["events"] if e["kind"] == "request"][-1]
        body = json.loads(event["body"])
        if tamper == "choice":
            body["tool_choice"] = "auto"
        elif tamper == "missing":
            body["messages"] = [m for m in body["messages"] if m.get("tool_call_id") != "first"]
        else:
            next(m for m in body["messages"] if m.get("tool_call_id") == "last")["content"] = "{}"
        event["body"] = json.dumps(body)
    with pytest.raises(ValueError):
        audit.audit(result)


def test_audit_finalization_not_sent_when_resource_limit_blocks_it(evidence_modules):
    audit, _ = evidence_modules
    loop, _, _ = runner(
        [completion([call()])],
        limits=LoopLimits(max_steps=2, max_total_request_bytes=5000),
    )
    initial_size = len(json.dumps(loop.initial_request(MESSAGES), separators=(",", ":")).encode())
    loop.configuration = loop.configuration.model_copy(
        update={
            "limits": LoopLimits(max_steps=2, max_total_request_bytes=initial_size + 10),
        }
    )
    report = audit.audit(loop.run(MESSAGES))
    assert report["termination"] == "total_request_byte_limit"
    assert report["finalization_requested"] and report["finalization_requests_sent"] == 0


@pytest.mark.parametrize("base_url", [None, "http://192.168.30.62:8080"])
@pytest.mark.parametrize(
    "tamper", [None, "control", "generation", "source", "limits", "prompt", "endpoint"]
)
def test_candidate_isolates_budget_message_and_reuses_exact_controls(
    tmp_path,
    evidence_modules,
    tamper,
    base_url,
):
    _, prepare = evidence_modules
    content = "class Invoice {}"
    context = json.dumps(
        {"repository_evidence": [{"path": "src/Invoice.java", "content": content}]}
    )
    messages = [
        {"role": "system", "content": context},
        {"role": "system", "content": GUIDANCE},
        MESSAGES[-1],
    ]
    loop, _, _ = runner([])
    current = loop.initial_request(messages)
    old = {**current, "messages": messages}
    control = {k: copy.deepcopy(v) for k, v in old.items() if k not in {"tools", "tool_choice"}}
    control["messages"][-2]["content"] = "No tools"
    manifest = {
        "format_identity": prepare.IDENTITY,
        "repository": {},
        "endpoint": {},
        "tool_limits": {},
        "verification": None,
        "tasks": [],
    }
    frozen, historical = tmp_path / "frozen", tmp_path / "old"
    for directory, body in ((frozen, current), (historical, old)):
        directory.mkdir()
        prepare.write_json(directory / "freeze.json", manifest)
        prepare.write_json(directory / "tools-invoice.json", body)
        prepare.write_json(directory / "control-invoice.json", control)
        prepare.write_json(
            directory / "source-manifest.json",
            {
                "src/Invoice.java": prepare.digest(content.encode()),
            },
        )
    if base_url is not None:
        migrated = {**manifest, "endpoint": {"base_url": base_url}}
        (frozen / "freeze.json").write_text(json.dumps(migrated), encoding="utf-8")
    if tamper:
        name = "tools-invoice.json"
        body = copy.deepcopy(current)
        if tamper == "control":
            name, body = "control-invoice.json", {**control, "temperature": 1}
        elif tamper == "generation":
            body["temperature"] = 1
        elif tamper == "source":
            name, body = "source-manifest.json", {"src/Invoice.java": "changed"}
        elif tamper == "limits":
            name, body = "freeze.json", {**manifest, "tool_limits": {"max_total_calls": 30}}
        elif tamper == "endpoint":
            name = "freeze.json"
            body = {**manifest, "endpoint": {"base_url": base_url, "request_timeout_ms": 1}}
        else:
            body["messages"][-1]["content"] = "Changed prompt"
        (frozen / name).write_text(json.dumps(body), encoding="utf-8")
    tasks = [{"task_id": "invoice", "prompt": "Find Invoice"}]
    if tamper:
        with pytest.raises(ValueError):
            prepare.validate_candidate(frozen, historical, tasks, base_url=base_url)
    else:
        assert prepare.validate_candidate(frozen, historical, tasks, base_url=base_url)[0][
            "control_byte_identical"
        ]
