from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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


class SmcConfig(StrictModel):
    schema_version: Literal[1] = 1
    project: ProjectConfig = ProjectConfig()
    storage: StorageConfig = StorageConfig()
    scan: ScanConfig = ScanConfig()
    knowledge: KnowledgeConfig = KnowledgeConfig()
    patterns: Path = Path("patterns")
