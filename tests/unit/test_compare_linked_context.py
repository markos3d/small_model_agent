import copy
import importlib.util
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "compare_linked_context", Path(__file__).parents[2] / "scripts/compare_linked_context.py"
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


@pytest.mark.parametrize("system", [None, "Use Grep, Glob and Bash to inspect source."])
def test_tool_free_variant_preserves_canonical_messages_and_generation(system):
    messages = ([{"role": "system", "content": system}] if system else []) + [
        {"role": "user", "content": "Investigate invoice behavior."}
    ]
    body = {
        "model": "frozen-model",
        "temperature": 0,
        "max_tokens": 32768,
        "messages": messages,
        "stream": False,
    }
    before = copy.deepcopy(body)
    result = module.tool_free_request(body)
    assert body == before
    assert result["messages"][-1] == body["messages"][-1]
    assert result["messages"][:-2] == body["messages"][:-1]
    assert result["messages"][-2] == {"role": "system", "content": module.NO_TOOLS}
    assert {k: v for k, v in result.items() if k != "messages"} == {
        k: v for k, v in body.items() if k != "messages"
    }
    assert "tools" not in result


def test_refuses_tool_enabled_or_incompatible_request():
    with pytest.raises(ValueError):
        module.tool_free_request({"tools": [], "messages": [{"role": "user"}]})
    with pytest.raises(ValueError):
        module.tool_free_request({"messages": []})
