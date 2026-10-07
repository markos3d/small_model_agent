"""The quality comparison must reject unequal treatment inputs and source leakage."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest


@pytest.fixture
def quality_module(monkeypatch):
    scripts = Path(__file__).parents[2] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    spec = importlib.util.spec_from_file_location(
        "prepare_tool_quality_experiment", scripts / "prepare_tool_quality_experiment.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("violation", [None, "generation", "source", "reference", "prompt"])
def test_pair_isolation_and_source_contract(tmp_path, quality_module, violation):
    module = quality_module
    source = {"src/Invoice.java": module.digest(b"class Invoice {}")}
    context = {"repository_evidence": [{"path": "src/Invoice.java", "content": "class Invoice {}"}]}
    if violation == "source":
        # Both variants receiving the same unapproved content must still be rejected.
        context["repository_evidence"][0]["content"] = "evaluator-only answer key"
    control = {
        "model": "fixture",
        "temperature": 0,
        "messages": [
            {"role": "system", "content": json.dumps(context)},
            {"role": "system", "content": "No tools"},
            {"role": "user", "content": "Audit invoice"},
        ],
    }
    tools = copy.deepcopy(control)
    tools["messages"][-2]["content"] = "Use tools"
    tools["tools"] = [{"type": "function"}] * 5
    tools["tool_choice"] = "auto"
    if violation == "generation":
        tools["temperature"] = 0.5
    if violation == "prompt":
        tools["messages"][-1]["content"] = "A more helpful question"
    files = {}
    for mode, body in (("control", control), ("tools", tools)):
        path = tmp_path / f"{mode}-invoice.json"
        path.write_text(json.dumps(body), encoding="utf-8")
        files[path.name] = module.digest(path.read_bytes())
    module.write_json(
        tmp_path / "freeze.json",
        {
            "files": files,
            "tasks": [
                {
                    "task_id": "invoice",
                    "configuration": {"reuse_read_context": violation == "reference"},
                    "control_configuration": {"reuse_read_context": False},
                }
            ],
        },
    )
    tasks = [{"task_id": "invoice", "prompt": "Audit invoice", "cohort": "fresh"}]
    if violation:
        with pytest.raises(AssertionError):
            module.validate_pairs(tmp_path, tasks, source)
    else:
        result = module.validate_pairs(tmp_path, tasks, source)
        assert result[0]["same_initial_context_prompt_and_generation"] is True
        assert result[0]["initial_paths"] == ["src/Invoice.java"]
