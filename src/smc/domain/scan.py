from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class ScanStatus(StrEnum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class ScanRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: str = Field(min_length=1)
    repository_id: str = Field(min_length=1)
    started_at: datetime
    completed_at: datetime | None = None
    status: ScanStatus
    schema_version: int = Field(ge=1)
