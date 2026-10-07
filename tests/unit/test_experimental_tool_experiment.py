import importlib.util
import json
from pathlib import Path

import pytest

from smc.application.repository_tools import RepositoryTools
from smc.application.tool_governor import ToolGovernor
from tests.unit.test_experimental_tool_runner import Source, Transport, artifact, call, completion

SPEC = importlib.util.spec_from_file_location(
    "experimental_tool_loop", Path(__file__).parents[2] / "scripts/experimental_tool_loop.py"
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


@pytest.fixture
def experiment(tmp_path, monkeypatch):
    controls = tmp_path / "controls"
    controls.mkdir()
    control = {
        "model": "fake-model",
        "temperature": 0,
        "stream": False,
        "max_tokens": 32768,
        "chat_template_kwargs": {"enable_thinking": True},
        "messages": [
            {"role": "system", "content": "Original repository context"},
            {
                "role": "system",
                "content": "This experiment provides no tools and no tool execution loop. "
                "Frozen control.",
            },
            {"role": "user", "content": "Find Invoice"},
        ],
    }
    data = json.dumps(control).encode()
    (controls / "linked-no-tools-invoice.json").write_bytes(data)
    module.write_json(
        controls / "freeze.json",
        {
            "repository_revision": "abc",
            "requests": {"linked-no-tools-invoice.json": module.digest(data)},
            "endpoint": {
                "base_url": "http://localhost:8000",
                "served_model_id": "fake-model",
                "request_timeout_ms": 1000,
            },
        },
    )
    state = {"root": str(tmp_path), "revision": "abc"}
    monkeypatch.setattr(
        module, "repository_state", lambda root: (state, {"src/Invoice.java": "digest"})
    )
    monkeypatch.setattr(module, "implementation", lambda: {"fixture": "version1"})
    monkeypatch.setattr(
        module,
        "build_runtime_tools",
        lambda *args, **kwargs: ToolGovernor(
            RepositoryTools(Source(), (artifact(),), (), (), ()).definitions(),
            limits=kwargs["limits"],
        ),
    )
    output = tmp_path / "freeze"
    manifest = module.prepare(tmp_path, controls, output)
    authority = tmp_path / "authority.json"
    module.write_json(
        authority,
        {
            "freeze_sha256": module.digest((output / "freeze.json").read_bytes()),
            "endpoint": manifest["endpoint"],
            "allow_dynamic_eligible_source_content": True,
            "allow_named_verification": False,
        },
    )
    return output, authority, data


def test_freeze_keeps_control_bytes_and_generation_and_adds_real_definitions(experiment):
    output, _, data = experiment
    assert (output / "control-invoice.json").read_bytes() == data
    control = json.loads(data)
    request = json.loads((output / "tools-invoice.json").read_bytes())
    assert request["messages"][1] == control["messages"][0]
    assert request["messages"][-1] == control["messages"][-1]
    assert request["messages"][-2]["content"] == module.GUIDANCE
    assert request["tools"] and request["tool_choice"] == "auto"
    assert {k: v for k, v in request.items() if k not in ("tools", "tool_choice", "messages")} == {
        k: v for k, v in control.items() if k != "messages"
    }
    manifest = json.loads((output / "freeze.json").read_bytes())
    assert manifest["status"] == "offline_not_run"
    for name, expected in manifest["files"].items():
        assert module.digest((output / name).read_bytes()) == expected


def test_read_reuse_is_frozen_opt_in_and_keeps_initial_wire_and_control_unchanged(experiment):
    original, _, data = experiment
    output = original.parent / "reuse"
    freeze = module.prepare(
        original.parent, original.parent / "controls", output, reuse_read_context=True
    )
    assert freeze["tasks"][0]["configuration"]["reuse_read_context"] is True
    assert freeze["tasks"][0]["control_configuration"]["reuse_read_context"] is False
    assert (output / "tools-invoice.json").read_bytes() == (
        original / "tools-invoice.json"
    ).read_bytes()
    assert (output / "control-invoice.json").read_bytes() == data


def test_frozen_run_saves_every_real_exchange_and_refuses_overwrite(experiment, tmp_path):
    frozen, authority, _ = experiment
    transport = Transport(
        [
            completion([call()]),
            completion([call("read_file", {"path": "src/Invoice.java"}, "two")]),
            completion(content="Found Invoice."),
        ]
    )
    output = tmp_path / "run"
    result = module.run(frozen, "invoice", output, authority, transport=transport)
    assert result["termination"] == "completed"
    events = [json.loads(line) for line in (output / "events.jsonl").read_text().splitlines()]
    assert events == result["events"]
    assert json.loads((output / "result.json").read_bytes()) == result
    with pytest.raises(FileExistsError):
        module.run(frozen, "invoice", output, authority, transport=transport)
    assert len(transport.requests) == 3


@pytest.mark.parametrize(
    "tamper", ["request", "authority", "implementation", "repository", "schema"]
)
def test_tampered_frozen_inputs_block_network(experiment, tmp_path, monkeypatch, tamper):
    frozen, authority, _ = experiment
    if tamper == "request":
        (frozen / "tools-invoice.json").write_text("{}")
    elif tamper == "authority":
        authority.write_text("{}")
    elif tamper == "implementation":
        monkeypatch.setattr(module, "implementation", lambda: {})
    elif tamper == "repository":
        monkeypatch.setattr(module, "repository_state", lambda root: ({}, {}))
    else:
        monkeypatch.setattr(module, "build_runtime_tools", lambda *args, **kwargs: ToolGovernor(()))
    transport = Transport([])
    with pytest.raises(ValueError):
        module.run(frozen, "invoice", tmp_path / "run", authority, transport=transport)
    assert not transport.requests
    assert not (tmp_path / "run").exists()


def test_preparation_refuses_existing_directory(experiment, tmp_path):
    frozen, _, _ = experiment
    with pytest.raises(FileExistsError):
        module.prepare(tmp_path, tmp_path / "controls", frozen)


def test_control_run_preserves_frozen_wire_bytes_without_tools(experiment, tmp_path):
    frozen, authority, original = experiment
    received = []
    delegate = Transport([completion(content="Control answer")])

    def transport(url, data, timeout):
        received.append(data)
        return delegate(url, data, timeout)

    result = module.run(
        frozen, "invoice", tmp_path / "control-run", authority, mode="control", transport=transport
    )
    assert received == [original]
    assert result["termination"] == "completed" and result["calls"] == 0
    assert "tools" not in result["initial_request"]
    assert result["configuration"]["limits"]["max_steps"] == 1
