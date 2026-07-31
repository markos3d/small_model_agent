"""Closed domain contract for a deterministic stored-context packet payload."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.context_explanation import ContextExplanation


class StoredContextPacketContractIdentity(BaseModel):
    """Stable name and version of one stored-context packet contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_STORED_CONTEXT_PACKET_V1 = StoredContextPacketContractIdentity(
    name="canonical_stored_context_packet",
    version=1,
)


class StoredContextPacket(BaseModel):
    """Canonical storable payload over one complete context explanation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_identity: StoredContextPacketContractIdentity
    source_explanation: ContextExplanation

    @model_validator(mode="after")
    def validate_packet(self) -> StoredContextPacket:
        if self.contract_identity != CANONICAL_STORED_CONTEXT_PACKET_V1:
            raise ValueError("stored context packet requires the supported contract identity")
        return self
