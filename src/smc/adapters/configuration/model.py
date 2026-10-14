from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    OpenAiCompatibleRunnerEndpointConfiguration,
)
from smc.domain.context_patterns import ProjectStackVersion
from smc.domain.tool_policy import ToolLimits

DEFAULT_BENCHMARK_RUNNER_ENDPOINT = OpenAiCompatibleRunnerEndpointConfiguration(
    base_url="http://localhost:8000",
    served_model_id="unsloth/Qwen3.8-27B-NVFP4",
    request_timeout_ms=3_600_000,
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProjectConfig(StrictModel):
    name: str = Field(default="smc-project", min_length=1)
    root: Path = Path(".")
    stacks: list[Literal["angular", "spring", "postgres"]] = []


class StorageConfig(StrictModel):
    metadata: Literal["sqlite"] = "sqlite"
    path: Path = Path(".smc/smc.db")
    benchmark_traces_path: Path = Path(".smc/benchmark-traces.db")


class ScanConfig(StrictModel):
    max_file_size_bytes: int = Field(default=2 * 1024 * 1024, gt=0)
    allow_internal_symlinks: bool = True


class KnowledgeConfig(StrictModel):
    company: Path = Path("knowledge/company")
    project: Path = Path("knowledge/project")
    stack: Path = Path("knowledge/stack")


class BenchmarkConfig(StrictModel):
    runner: OpenAiCompatibleRunnerEndpointConfiguration = DEFAULT_BENCHMARK_RUNNER_ENDPOINT
    human_scorer_authentication_registry_path: Path = Path(".smc/human-scorer-authentication.json")


class McpReadToolConfig(StrictModel):
    local_name: str = Field(pattern=r"^mcp_[a-z][a-z0-9_]{0,60}$")
    remote_name: str = Field(min_length=1, max_length=100)
    endpoint: str
    read_only: Literal[True]
    timeout_seconds: int = Field(default=30, ge=1, le=180, strict=True)

    @field_validator("endpoint")
    @classmethod
    def validate_endpoint(cls, value: str) -> str:
        url = urlsplit(value)
        if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
            raise ValueError("MCP endpoint requires HTTP(S) without embedded credentials")
        if url.query or url.fragment:
            raise ValueError("MCP endpoint cannot contain query parameters or fragments")
        return value


class PlanningConfig(StrictModel):
    retrieval: Literal["lexical", "hybrid"] = "hybrid"
    excerpt_selection: Literal["lexical", "syntax"] = "lexical"
    maximum_tokens: int = Field(default=32768, ge=2, strict=True)
    maximum_output: int = Field(default=8192, ge=1, strict=True)
    evidence_rounds: int = Field(default=2, ge=1, le=2, strict=True)
    thinking: bool = Field(default=True, strict=True)
    request_retries: int = Field(default=0, ge=0, le=2, strict=True)
    verify_claims: bool = Field(default=False, strict=True)
    follow_up_declarations: bool = Field(default=True, strict=True)
    embeddings: OpenAiCompatibleRunnerEndpointConfiguration | None = None
    reranker: OpenAiCompatibleRunnerEndpointConfiguration | None = None
    task_intents: tuple[str, ...] = ()
    stack_versions: tuple[ProjectStackVersion, ...] = ()
    repair_attempts: int = Field(default=0, ge=0, le=1, strict=True)
    persist_sessions: bool = True
    tool_limits: ToolLimits = ToolLimits()
    mcp_read_tools: tuple[McpReadToolConfig, ...] = ()

    @model_validator(mode="after")
    def validate_budget(self) -> "PlanningConfig":
        if self.maximum_output >= self.maximum_tokens:
            raise ValueError("planning output reserve must be smaller than context")
        return self


class ExecutionConfig(StrictModel):
    enabled: bool = Field(default=False, strict=True)
    test_commands: dict[str, tuple[str, ...]] = Field(default_factory=dict, max_length=8)
    test_timeout_seconds: int = Field(default=120, ge=1, le=600, strict=True)
    test_output_bytes: int = Field(default=65536, ge=1024, le=262144, strict=True)

    @field_validator("test_commands")
    @classmethod
    def validate_commands(cls, value: dict[str, tuple[str, ...]]) -> dict[str, tuple[str, ...]]:
        for name, argv in value.items():
            if (
                not name
                or len(name) > 100
                or not argv
                or len(argv) > 64
                or any(
                    not argument or "\x00" in argument or len(argument) > 4096 for argument in argv
                )
            ):
                raise ValueError("invalid_test_command")
            if argv[0].lower().endswith((".cmd", ".bat")):
                raise ValueError("test_command_requires_executable")
        return value


class SmcConfig(StrictModel):
    schema_version: Literal[1] = 1
    project: ProjectConfig = ProjectConfig()
    storage: StorageConfig = StorageConfig()
    scan: ScanConfig = ScanConfig()
    knowledge: KnowledgeConfig = KnowledgeConfig()
    patterns: Path = Path("patterns")
    benchmark: BenchmarkConfig = BenchmarkConfig()
    planning: PlanningConfig = PlanningConfig()
    execution: ExecutionConfig = ExecutionConfig()
