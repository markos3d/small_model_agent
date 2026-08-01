from __future__ import annotations

from dataclasses import dataclass, field

from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.application.run_stored_context_packet_use_case import (
    BuildAndPersistStoredContextPacketRequest,
    DeterministicStoredContextPacketUseCase,
)
from smc.domain.context import SerializedContext
from smc.domain.context_explanation import (
    CANONICAL_CONTEXT_EXPLAINER_V1,
    ContextExplanation,
)
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from smc.domain.stored_context_packet import StoredContextPacket


@dataclass
class _PacketPersistenceSpy:
    calls: list[tuple[str, StoredContextPacket]] = field(default_factory=list)

    def replace(self, session_id: str, packet: StoredContextPacket) -> None:
        self.calls.append((session_id, packet))


def _explanation() -> ContextExplanation:
    return ContextExplanation.model_construct(
        explainer_identity=CANONICAL_CONTEXT_EXPLAINER_V1,
        source_context=SerializedContext.model_construct(),
    )


def test_use_case_builds_and_persists_the_same_packet_under_the_session_id() -> None:
    persistence = _PacketPersistenceSpy()
    explanation = _explanation()

    result = DeterministicStoredContextPacketUseCase(persistence).run(
        BuildAndPersistStoredContextPacketRequest(
            session_id="session-123",
            explanation_result=explanation,
        )
    )

    assert isinstance(result, StoredContextPacket)
    assert result.source_explanation is explanation
    assert persistence.calls == [("session-123", result)]
    assert persistence.calls[0][1] is result


def test_use_case_passes_build_failure_through_by_identity_without_persistence() -> None:
    failure = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(text=" invalid", artifacts=())
    )
    assert isinstance(failure, RepositoryCandidateRetrievalFailure)
    persistence = _PacketPersistenceSpy()

    result = DeterministicStoredContextPacketUseCase(persistence).run(
        BuildAndPersistStoredContextPacketRequest(
            session_id="session-123",
            explanation_result=failure,
        )
    )

    assert result is failure
    assert persistence.calls == []
