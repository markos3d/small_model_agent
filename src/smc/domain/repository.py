from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class RepositoryDescriptor(BaseModel):
    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    id: str = Field(min_length=1)
    root: Path
    commit_sha: str | None = None
