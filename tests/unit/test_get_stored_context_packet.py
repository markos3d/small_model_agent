from __future__ import annotations

from dataclasses import dataclass, field

import pytest
from pydantic import ValidationError

from smc.application.get_stored_context_packet import (
    GetStoredContextPacketRequest,
    StoredContextPacketLookup,
    StoredContextPacketLookupOutcomeCode,
    StoredContextPacketNotFound,
)
from smc.domain.context_explanation import ContextExplanation
from smc.domain.stored_context_packet import (
    CANONICAL_STORED_CONTEXT_PACKET_V1,
    StoredContextPacket,
)


@dataclass
class _PacketReaderStub:
    packet: StoredContextPacket | None
    calls: list[str] = field(default_factory=list)

    def get(self, session_id: str) -> StoredContextPacket | None:
        self.calls.append(session_id)
        return self.packet


def _packet() -> StoredContextPacket:
    return StoredContextPacket.model_construct(
        contract_identity=CANONICAL_STORED_CONTEXT_PACKET_V1,
        source_explanation=ContextExplanation.model_construct(),
    )


def test_existing_session_packet_is_returned_unchanged() -> None:
    packet = _packet()
    reader = _PacketReaderStub(packet)

    result = StoredContextPacketLookup(reader).get(
        GetStoredContextPacketRequest(session_id="session-123")
    )

    assert result is packet
    assert reader.calls == ["session-123"]


def test_missing_session_packet_returns_explicit_typed_result() -> None:
    reader = _PacketReaderStub(None)

    result = StoredContextPacketLookup(reader).get(
        GetStoredContextPacketRequest(session_id="session-123")
    )

    assert result == StoredContextPacketNotFound(
        outcome=StoredContextPacketLookupOutcomeCode.NOT_FOUND,
        session_id="session-123",
    )
    assert reader.calls == ["session-123"]


def test_lookup_contracts_are_closed_immutable_and_strict() -> None:
    request = GetStoredContextPacketRequest(session_id="session-123")
    result = StoredContextPacketNotFound(
        outcome=StoredContextPacketLookupOutcomeCode.NOT_FOUND,
        session_id="session-123",
    )

    with pytest.raises(ValidationError):
        request.session_id = "other"
    with pytest.raises(ValidationError):
        StoredContextPacketNotFound.model_validate({**result.model_dump(), "unknown": "rejected"})
    with pytest.raises(ValidationError):
        GetStoredContextPacketRequest.model_validate({"session_id": 123})
