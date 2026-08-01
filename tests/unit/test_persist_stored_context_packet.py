from __future__ import annotations

from dataclasses import dataclass, field

from smc.application.build_stored_context_packet import StoredContextPacketResult
from smc.application.persist_stored_context_packet import (
    PersistStoredContextPacketRequest,
    StoredContextPacketPersistenceCoordinator,
)
from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.domain.context_explanation import ContextExplanation
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from smc.domain.stored_context_packet import (
    CANONICAL_STORED_CONTEXT_PACKET_V1,
    StoredContextPacket,
)


@dataclass
class _PacketPersistenceSpy:
    packets: dict[str, StoredContextPacket] = field(default_factory=dict)
    calls: list[tuple[str, StoredContextPacket]] = field(default_factory=list)

    def replace(self, session_id: str, packet: StoredContextPacket) -> None:
        self.calls.append((session_id, packet))
        self.packets[session_id] = packet


def _packet() -> StoredContextPacket:
    return StoredContextPacket.model_construct(
        contract_identity=CANONICAL_STORED_CONTEXT_PACKET_V1,
        source_explanation=ContextExplanation.model_construct(),
    )


def _persist(
    coordinator: StoredContextPacketPersistenceCoordinator,
    session_id: str,
    packet_result: StoredContextPacketResult,
) -> StoredContextPacketResult:
    return coordinator.persist(
        PersistStoredContextPacketRequest(
            session_id=session_id,
            packet_result=packet_result,
        )
    )


def test_successful_packet_is_replaced_by_session_and_returned_unchanged() -> None:
    persistence = _PacketPersistenceSpy()
    coordinator = StoredContextPacketPersistenceCoordinator(persistence)
    first = _packet()
    replacement = _packet()

    first_result = _persist(coordinator, "session-123", first)
    replacement_result = _persist(coordinator, "session-123", replacement)

    assert first_result is first
    assert replacement_result is replacement
    assert persistence.calls == [
        ("session-123", first),
        ("session-123", replacement),
    ]
    assert persistence.packets == {"session-123": replacement}


def test_upstream_packet_build_failure_passes_through_without_persistence() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" invalid", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    persistence = _PacketPersistenceSpy()

    result = _persist(
        StoredContextPacketPersistenceCoordinator(persistence),
        "session-123",
        failure,
    )

    assert result is failure
    assert persistence.calls == []
    assert persistence.packets == {}
