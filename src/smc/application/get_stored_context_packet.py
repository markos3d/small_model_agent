"""Retrieve one session-owned stored-context packet."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from smc.application.ports.stored_context_packet_reader import (
    StoredContextPacketReadPort,
)
from smc.domain.stored_context_packet import StoredContextPacket


class StoredContextPacketLookupOutcomeCode(StrEnum):
    NOT_FOUND = "not_found"


class GetStoredContextPacketRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    session_id: str = Field(strict=True)


class StoredContextPacketNotFound(BaseModel):
    """Explicit result when a task session has no stored context packet."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: StoredContextPacketLookupOutcomeCode
    session_id: str = Field(strict=True)


type StoredContextPacketLookupResult = StoredContextPacket | StoredContextPacketNotFound


class StoredContextPacketLookup:
    """Return an existing packet unchanged or an explicit not-found result."""

    def __init__(self, reader: StoredContextPacketReadPort) -> None:
        self._reader = reader

    def get(self, request: GetStoredContextPacketRequest) -> StoredContextPacketLookupResult:
        packet = self._reader.get(request.session_id)
        if packet is not None:
            return packet
        return StoredContextPacketNotFound(
            outcome=StoredContextPacketLookupOutcomeCode.NOT_FOUND,
            session_id=request.session_id,
        )
