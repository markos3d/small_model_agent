"""One task-local interface for visibility, limits, validation and tool-call traces."""

import hashlib
import json
import time
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError

from smc.domain.tool_policy import ToolLimits, ToolPhase


class ToolPolicyFailure(Exception):
    pass


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    phases: frozenset[ToolPhase]
    parameters: type[BaseModel]
    invoke: Callable[[BaseModel], dict[str, object]]


class ToolGovernor:
    def __init__(
        self,
        definitions: tuple[ToolDefinition, ...],
        *,
        limits: ToolLimits | None = None,
        phase: ToolPhase = ToolPhase.ANALYZE,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._tools = {item.name: item for item in definitions}
        if len(self._tools) != len(definitions):
            raise ValueError("duplicate tool registration")
        self._limits, self._phase, self._clock = limits or ToolLimits(), phase, clock
        self._started = clock()
        self._names: Counter[str] = Counter()
        self._signatures: Counter[str] = Counter()
        self._failed = 0
        self._traces: list[dict[str, object]] = []
        self._stopped: str | None = None

    @property
    def limits(self) -> ToolLimits:
        return self._limits

    @property
    def traces(self) -> list[dict[str, object]]:
        return [dict(item) for item in self._traces]

    def transition(self, phase: ToolPhase) -> None:
        allowed = {
            ToolPhase.ANALYZE: ToolPhase.PLAN,
            ToolPhase.PLAN: ToolPhase.EXECUTE,
            ToolPhase.EXECUTE: ToolPhase.VERIFY,
        }
        if self._stopped or allowed.get(self._phase) != phase:
            raise ToolPolicyFailure("invalid_phase_transition")
        self._phase, self._started = phase, self._clock()

    def visible_tools(self) -> list[dict[str, object]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters.model_json_schema(),
            }
            for _, tool in sorted(self._tools.items())
            if self._phase in tool.phases
        ]

    def remaining_calls(self) -> tuple[int, dict[str, int]]:
        """Read-only counters; callers must still execute through call()."""
        return (
            max(0, self._limits.max_total_calls - len(self._traces)),
            {
                name: max(0, self._limits.max_same_tool_calls - self._names[name])
                for name, tool in sorted(self._tools.items())
                if self._phase in tool.phases
            },
        )

    def validate_call(self, name: str, arguments: Mapping[str, object]) -> BaseModel:
        """Validate visibility/schema without invoking a handler or consuming budget.

        This does not validate source availability or grant execution authority.
        """
        tool = self._tools.get(name)
        if tool is None or self._phase not in tool.phases:
            raise ToolPolicyFailure("tool_not_allowed")
        try:
            parameters = tool.parameters.model_validate(dict(arguments))
        except ValidationError:
            raise ToolPolicyFailure("invalid_arguments") from None
        canonical = json.dumps(parameters.model_dump(mode="json"), sort_keys=True, allow_nan=False)
        if len(canonical.encode("utf-8")) > 65536:
            raise ToolPolicyFailure("tool_argument_limit")
        return parameters

    def call(self, name: str, arguments: Mapping[str, object]) -> dict[str, object]:
        signature = "invalid_arguments"
        reason = "completed"
        try:
            if self._stopped:
                raise ToolPolicyFailure(self._stopped)
            if len(self._traces) >= self._limits.max_total_calls:
                raise ToolPolicyFailure("total_call_limit")
            if self._clock() - self._started >= self._limits.max_phase_duration_seconds:
                raise ToolPolicyFailure("phase_timeout")
            tool = self._tools.get(name)
            if tool is None or self._phase not in tool.phases:
                raise ToolPolicyFailure("tool_not_allowed")
            parameters = tool.parameters.model_validate(dict(arguments))
            canonical = json.dumps(
                parameters.model_dump(mode="json"), sort_keys=True, allow_nan=False
            )
            if len(canonical.encode("utf-8")) > 65536:
                raise ToolPolicyFailure("tool_argument_limit")
            signature = hashlib.sha256((name + canonical).encode("utf-8")).hexdigest()
            if self._signatures[signature] >= self._limits.max_identical_calls:
                raise ToolPolicyFailure("identical_call_limit")
            if self._names[name] >= self._limits.max_same_tool_calls:
                raise ToolPolicyFailure("same_tool_call_limit")
            self._names[name] += 1
            self._signatures[signature] += 1
            result = tool.invoke(parameters)
            encoded = json.dumps(result, ensure_ascii=False, allow_nan=False).encode("utf-8")
            if len(encoded) > self._limits.max_output_bytes:
                raise ToolPolicyFailure("tool_output_limit")
            if self._clock() - self._started >= self._limits.max_phase_duration_seconds:
                raise ToolPolicyFailure("phase_timeout")
            result_digest = hashlib.sha256(encoded).hexdigest()
            if len(self._traces) >= 3:
                a, b, c = self._traces[-3:]
                if (
                    a["signature"] == c["signature"]
                    and b["signature"] == signature
                    and a.get("result_sha256") == c.get("result_sha256")
                    and b.get("result_sha256") == result_digest
                ):
                    raise ToolPolicyFailure("alternating_loop")
            self._traces.append(
                {
                    "tool": name,
                    "phase": self._phase.value,
                    "signature": signature,
                    "reason": reason,
                    "result_sha256": result_digest,
                }
            )
            return result
        except ToolPolicyFailure as error:
            reason = str(error)
            if reason != "tool_not_allowed":
                self._stopped = reason
        except ValidationError:
            reason = "invalid_arguments"
        except Exception as error:
            reported = getattr(error, "reason", None)
            reason = (
                reported if reported in ("source_changed", "source_unavailable") else "tool_failed"
            )
        self._failed += 1
        if self._failed >= self._limits.max_failed_calls:
            self._stopped = "failed_call_limit"
        # Do not retain raw arguments, tool output or transport exception details.
        if len(self._traces) <= self._limits.max_total_calls:
            self._traces.append(
                {
                    "tool": name if name in self._tools else "unknown",
                    "phase": self._phase.value,
                    "signature": signature,
                    "reason": reason,
                }
            )
        raise ToolPolicyFailure(reason) from None
