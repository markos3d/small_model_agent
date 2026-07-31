"""Closed domain contract for deterministic structured context explanation."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context import SerializedContext


class ContextExplainerIdentity(BaseModel):
    """Stable name and version of one context explanation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXT_EXPLAINER_V1 = ContextExplainerIdentity(
    name="canonical_context_explanation",
    version=1,
)


class ContextExplanation(BaseModel):
    """Canonical explanation boundary over one complete serialized context."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    explainer_identity: ContextExplainerIdentity
    source_context: SerializedContext

    @model_validator(mode="after")
    def validate_explanation(self) -> ContextExplanation:
        if self.explainer_identity != CANONICAL_CONTEXT_EXPLAINER_V1:
            raise ValueError("context explanation requires the supported explainer identity")
        return self
