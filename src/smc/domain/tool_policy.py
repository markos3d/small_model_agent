"""Phase visibility and bounded task-local tool execution policy."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ToolPhase(StrEnum):
    ANALYZE = "analyze"
    PLAN = "plan"
    EXECUTE = "execute"
    VERIFY = "verify"


class ToolLimits(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    max_total_calls: int = Field(default=20, ge=1, le=100)
    max_same_tool_calls: int = Field(default=8, ge=1, le=100)
    max_identical_calls: int = Field(default=2, ge=1, le=10)
    max_failed_calls: int = Field(default=4, ge=1, le=20)
    max_phase_duration_seconds: int = Field(default=180, ge=1, le=3600)
    max_output_bytes: int = Field(default=131072, ge=1, le=2097152)


READ_PHASES = frozenset({ToolPhase.ANALYZE, ToolPhase.PLAN})
