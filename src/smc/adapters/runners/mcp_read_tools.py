"""Explicit read-tool bindings for MCP 2025-11-25 Streamable HTTP JSON responses."""

import json
import urllib.request
from collections.abc import Callable

from pydantic import BaseModel, ConfigDict, Field

from smc.adapters.runners.vllm_planning_model import _NoRedirect
from smc.application.tool_governor import ToolDefinition
from smc.domain.tool_policy import READ_PHASES


class McpArguments(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    arguments: dict[str, object] = Field(default_factory=dict)


class McpReadTool:
    def __init__(
        self,
        endpoint: str,
        remote_name: str,
        *,
        timeout_seconds: float = 30,
        transport: Callable[[str, dict[str, object]], dict[str, object]] | None = None,
    ) -> None:
        self._endpoint, self._name, self._timeout = endpoint, remote_name, timeout_seconds
        self._session: str | None = None
        self._initialized = False
        self._sequence = 0
        self._transport = transport or self._request

    def definition(self, local_name: str) -> ToolDefinition:
        return ToolDefinition(
            local_name,
            "Operator-authorized external read-only tool.",
            READ_PHASES,
            McpArguments,
            self._invoke,
        )

    def _invoke(self, parameters: BaseModel) -> dict[str, object]:
        assert isinstance(parameters, McpArguments)
        if not self._initialized:
            result = self._transport(
                "initialize",
                {
                    "protocolVersion": "2025-11-25",
                    "capabilities": {},
                    "clientInfo": {"name": "smc", "version": "0.1.0"},
                },
            )
            if result.get("protocolVersion") != "2025-11-25":
                raise ValueError("unsupported_mcp_protocol")
            self._transport("notifications/initialized", {})
            self._initialized = True
        result = self._transport(
            "tools/call", {"name": self._name, "arguments": parameters.arguments}
        )
        if result.get("isError") or not isinstance(result.get("content"), list):
            raise ValueError("mcp_tool_failed")
        return result

    def _request(self, method: str, params: dict[str, object]) -> dict[str, object]:
        self._sequence += 1
        message: dict[str, object] = {"jsonrpc": "2.0", "method": method, "params": params}
        notification = method.startswith("notifications/")
        if not notification:
            message["id"] = self._sequence
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if method != "initialize":
            headers["MCP-Protocol-Version"] = "2025-11-25"
        if self._session:
            headers["Mcp-Session-Id"] = self._session
        request = urllib.request.Request(
            self._endpoint, data=json.dumps(message).encode("utf-8"), headers=headers, method="POST"
        )
        with urllib.request.build_opener(_NoRedirect()).open(
            request, timeout=self._timeout
        ) as response:
            if notification:
                if response.status != 202:
                    raise ValueError("invalid_mcp_notification_response")
                return {}
            if response.headers.get_content_type() != "application/json":
                raise ValueError("mcp_requires_json_response_mode")
            session = response.headers.get("Mcp-Session-Id")
            if session:
                self._session = session
            data = response.read(131073)
        if len(data) > 131072:
            raise ValueError("mcp_response_limit")
        value = json.loads(data)
        if (
            not isinstance(value, dict)
            or value.get("jsonrpc") != "2.0"
            or value.get("id") != self._sequence
            or "error" in value
            or not isinstance(value.get("result"), dict)
        ):
            raise ValueError("invalid_mcp_response")
        result: dict[str, object] = value["result"]
        return result
