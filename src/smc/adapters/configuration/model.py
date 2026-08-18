from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from smc.adapters.runners.openai_compatible_user_prompt_only_runner import (
    OpenAiCompatibleRunnerEndpointConfiguration,
)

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


class SmcConfig(StrictModel):
    schema_version: Literal[1] = 1
    project: ProjectConfig = ProjectConfig()
    storage: StorageConfig = StorageConfig()
    scan: ScanConfig = ScanConfig()
    knowledge: KnowledgeConfig = KnowledgeConfig()
    patterns: Path = Path("patterns")
    benchmark: BenchmarkConfig = BenchmarkConfig()
