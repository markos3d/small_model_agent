"""Model assessments of evidence support, never semantic or human acceptance."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ClaimAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    finding_index: int = Field(ge=0)
    rationale: str = Field(min_length=1, max_length=2000)
    status: Literal["supported", "insufficient", "contradicted"]


class ClaimSupportAssessment(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    findings: list[ClaimAssessment] = Field(max_length=20)
