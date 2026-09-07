import pytest

from smc.adapters.runners.mcp_read_tools import McpReadTool
from smc.adapters.runners.scoring_models import VllmEmbeddings, VllmReranker
from smc.application.tool_governor import ToolGovernor, ToolPolicyFailure
from smc.domain.tool_policy import ToolPhase


def test_embeddings_reconcile_indices_and_reuse_exact_cached_text(monkeypatch):
    provider = VllmEmbeddings("http://localhost:8001", "embedding")
    calls = []

    def post(path, body):
        calls.append(body)
        return {
            "model": "embedding",
            "data": [
                {"index": index, "embedding": [index + 1.0, 1.0]}
                for index in reversed(range(len(body["input"])))
            ],
        }

    monkeypatch.setattr(provider._client, "_post", post)
    assert provider.embed(["a", "b"]) == [[1.0, 1.0], [2.0, 1.0]]
    assert provider.embed(["b", "a"]) == [[2.0, 1.0], [1.0, 1.0]]
    assert len(calls) == 1


@pytest.mark.parametrize(
    "results",
    [
        [{"index": 0, "relevance_score": 1}, {"index": 0, "relevance_score": 2}],
        [{"index": True, "relevance_score": 1}],
        [{"index": 0, "relevance_score": float("nan")}],
        [],
    ],
)
def test_reranker_rejects_missing_duplicate_or_nonfinite_evidence(monkeypatch, results):
    provider = VllmReranker("http://localhost:8002", "rerank")
    monkeypatch.setattr(provider._client, "_post", lambda *args: {"results": results})
    with pytest.raises(ValueError):
        provider.score("query", ["a", "b"])


def test_mcp_is_initialized_once_and_remains_behind_phase_and_loop_limits():
    calls = []

    def transport(method, params):
        calls.append((method, params))
        if method == "initialize":
            return {"protocolVersion": "2025-11-25"}
        return {"content": [{"type": "text", "text": "external evidence"}]}

    binding = McpReadTool("http://localhost/mcp", "find_docs", transport=transport)
    governor = ToolGovernor((binding.definition("mcp_docs"),))
    for query in ("a", "b"):
        governor.call("mcp_docs", {"arguments": {"query": query}})
    assert [method for method, _ in calls] == [
        "initialize",
        "notifications/initialized",
        "tools/call",
        "tools/call",
    ]
    assert calls[-1][1]["name"] == "find_docs"
    assert "external evidence" not in str(governor.traces)
    governor = ToolGovernor((binding.definition("mcp_docs"),), phase=ToolPhase.EXECUTE)
    with pytest.raises(ToolPolicyFailure, match="tool_not_allowed"):
        governor.call("mcp_docs", {"arguments": {}})
    assert len(calls) == 4


def test_mcp_server_errors_are_sanitized():
    binding = McpReadTool(
        "http://localhost/mcp",
        "find_docs",
        transport=lambda method, params: (
            {"protocolVersion": "2025-11-25"}
            if method == "initialize"
            else {"isError": True, "content": [{"text": "private failure"}]}
        ),
    )
    governor = ToolGovernor((binding.definition("mcp_docs"),))
    with pytest.raises(ToolPolicyFailure, match="tool_failed"):
        governor.call("mcp_docs", {"arguments": {}})
    assert "private failure" not in str(governor.traces)
