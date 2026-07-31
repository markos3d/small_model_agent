"""Closed domain contract for deterministic structured context serialization."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.output_contract import SerializedOutputContractSection


class ContextSerializerIdentity(BaseModel):
    """Stable name and version of one context serialization contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_CONTEXT_SERIALIZER_V1 = ContextSerializerIdentity(
    name="canonical_context",
    version=1,
)


class SerializedContext(BaseModel):
    """Canonical structured context boundary over one complete output contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    serializer_identity: ContextSerializerIdentity
    output_contract_section: SerializedOutputContractSection

    @model_validator(mode="after")
    def validate_context(self) -> SerializedContext:
        if self.serializer_identity != CANONICAL_CONTEXT_SERIALIZER_V1:
            raise ValueError("serialized context requires the supported serializer identity")
        return self
