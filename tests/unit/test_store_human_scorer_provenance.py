from __future__ import annotations

from dataclasses import dataclass, field

from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.ports.human_scorer_provenance_storage import (
    HumanScorerProvenanceInvalidStoredEvidenceError,
)
from smc.application.store_human_scorer_provenance import (
    AtomicHumanScorerProvenanceStorageCoordinator,
    HumanScorerProvenanceStorageCoordinator,
    StoreAuthenticatedHumanScoringSheetRequest,
)
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.human_scorer_provenance import (
    HumanScorerProvenanceFound,
    HumanScorerProvenanceNotFound,
    HumanScorerProvenanceStorageFailure,
    create_human_scorer_provenance,
)
from smc.domain.user_prompt_only_completed_human_scoring_sheet_storage import (
    CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
    UserPromptOnlyCompletedHumanScoringSheetFound,
    UserPromptOnlyCompletedHumanScoringSheetNotFound,
    UserPromptOnlyCompletedHumanScoringSheetStorageFailure,
    UserPromptOnlyCompletedHumanScoringSheetStorageOutcome,
    UserPromptOnlyCompletedHumanScoringSheetStored,
)
from tests.unit.test_human_scorer_provenance import _principal
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import _completed_sheet
from tests.unit.test_store_user_prompt_only_trace_set import _TraceSetStorageFake
from tests.unit.test_user_prompt_only_trace_set import _trace_set


@dataclass
class _JointStorageFake:
    values: dict[str, tuple[bytes | None, bytes | None]] = field(default_factory=dict)
    fail: bool = False
    invalid: bool = False

    def create(
        self, run_id: str, completed_sheet_document_bytes: bytes, provenance_document_bytes: bytes
    ) -> tuple[bytes | None, bytes | None] | None:
        if self.invalid:
            raise HumanScorerProvenanceInvalidStoredEvidenceError()
        if self.fail:
            raise RuntimeError("secret sqlite detail")
        existing = self.values.get(run_id)
        if existing is not None:
            return existing
        self.values[run_id] = (completed_sheet_document_bytes, provenance_document_bytes)
        return None


def _coordinator(storage: _JointStorageFake) -> AtomicHumanScorerProvenanceStorageCoordinator:
    trace_set = _trace_set()
    traces = UserPromptOnlyTraceSetStorageCoordinator(
        _TraceSetStorageFake(values={trace_set.run_id: trace_set})
    )
    return AtomicHumanScorerProvenanceStorageCoordinator(
        storage, UserPromptOnlyHumanScoringSheetIngestor(traces)
    )


def test_atomic_creation_is_exactly_idempotent_and_different_principal_conflicts() -> None:
    trace_set = _trace_set()
    completed = _completed_sheet(trace_set)
    storage = _JointStorageFake()
    coordinator = _coordinator(storage)
    request = StoreAuthenticatedHumanScoringSheetRequest(
        completed_sheet=completed, authenticated_principal=_principal()
    )

    first = coordinator.store(request)
    repeated = coordinator.store(request)
    conflicting = coordinator.store(
        StoreAuthenticatedHumanScoringSheetRequest(
            completed_sheet=completed,
            authenticated_principal=_principal(principal_id="scorer-002"),
        )
    )

    assert isinstance(first, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert isinstance(repeated, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert first.completed_sheet is completed
    assert repeated.completed_sheet is completed
    assert isinstance(conflicting, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert conflicting.reason.value == "already_exists"


def test_existing_unattributed_sheet_is_never_filled_or_repaired() -> None:
    trace_set = _trace_set()
    completed = _completed_sheet(trace_set)
    storage = _JointStorageFake(values={trace_set.run_id: (completed.document_bytes, None)})

    result = _coordinator(storage).store(
        StoreAuthenticatedHumanScoringSheetRequest(
            completed_sheet=completed, authenticated_principal=_principal()
        )
    )

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert result.reason.value == "already_exists"
    assert storage.values[trace_set.run_id] == (completed.document_bytes, None)


def test_invalid_or_unavailable_joint_storage_is_sanitized() -> None:
    completed = _completed_sheet(_trace_set())
    request = StoreAuthenticatedHumanScoringSheetRequest(
        completed_sheet=completed, authenticated_principal=_principal()
    )

    invalid = _coordinator(_JointStorageFake(invalid=True)).store(request)
    unavailable = _coordinator(_JointStorageFake(fail=True)).store(request)

    assert isinstance(invalid, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert invalid.reason.value == "invalid_stored_evidence"
    assert isinstance(unavailable, UserPromptOnlyCompletedHumanScoringSheetStorageFailure)
    assert unavailable.reason.value == "storage_unavailable"
    assert "secret" not in unavailable.model_dump_json()


def test_canonical_provenance_bytes_are_the_second_joint_document() -> None:
    trace_set = _trace_set()
    completed = _completed_sheet(trace_set)
    principal = _principal()
    storage = _JointStorageFake()

    result = _coordinator(storage).store(
        StoreAuthenticatedHumanScoringSheetRequest(
            completed_sheet=completed, authenticated_principal=principal
        )
    )

    assert isinstance(result, UserPromptOnlyCompletedHumanScoringSheetStored)
    assert storage.values[trace_set.run_id] == (
        completed.document_bytes,
        create_human_scorer_provenance(trace_set.run_id, principal).document_bytes,
    )


@dataclass
class _ProvenanceLookupFake:
    value: bytes | None = None
    fail: bool = False
    invalid: bool = False
    calls: int = 0

    def get(self, run_id: str) -> bytes | None:
        del run_id
        self.calls += 1
        if self.invalid:
            raise HumanScorerProvenanceInvalidStoredEvidenceError()
        if self.fail:
            raise RuntimeError("secret storage detail")
        return self.value


@dataclass
class _CompletedLookupFake:
    result: object
    calls: int = 0

    def get(self, request: object) -> object:
        del request
        self.calls += 1
        return self.result


def test_lookup_reads_each_authority_once_and_retains_reconstructed_values() -> None:
    trace_set = _trace_set()
    completed = _completed_sheet(trace_set)
    provenance = create_human_scorer_provenance(trace_set.run_id, _principal())
    raw = _ProvenanceLookupFake(value=provenance.document_bytes)
    completed_lookup = _CompletedLookupFake(
        UserPromptOnlyCompletedHumanScoringSheetFound(
            format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
            outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.FOUND,
            completed_sheet=completed,
        )
    )

    result = HumanScorerProvenanceStorageCoordinator(
        raw,  # type: ignore[arg-type]
        completed_lookup,  # type: ignore[arg-type]
    ).get(trace_set.run_id)

    assert isinstance(result, HumanScorerProvenanceFound)
    assert result.completed_sheet is completed
    assert result.provenance.document_bytes is raw.value
    assert raw.calls == completed_lookup.calls == 1


def test_lookup_closes_absence_invalid_evidence_and_storage_unavailability() -> None:
    trace_set = _trace_set()
    absent_completed = UserPromptOnlyCompletedHumanScoringSheetNotFound(
        format_identity=CANONICAL_USER_PROMPT_ONLY_COMPLETED_HUMAN_SCORING_SHEET_STORAGE_V1,
        outcome=UserPromptOnlyCompletedHumanScoringSheetStorageOutcome.NOT_FOUND,
        run_id=trace_set.run_id,
    )

    absent = HumanScorerProvenanceStorageCoordinator(
        _ProvenanceLookupFake(),  # type: ignore[arg-type]
        _CompletedLookupFake(absent_completed),  # type: ignore[arg-type]
    ).get(trace_set.run_id)
    invalid = HumanScorerProvenanceStorageCoordinator(
        _ProvenanceLookupFake(value=b"secret corrupt evidence"),  # type: ignore[arg-type]
        _CompletedLookupFake(absent_completed),  # type: ignore[arg-type]
    ).get(trace_set.run_id)
    unavailable = HumanScorerProvenanceStorageCoordinator(
        _ProvenanceLookupFake(fail=True),  # type: ignore[arg-type]
        _CompletedLookupFake(absent_completed),  # type: ignore[arg-type]
    ).get(trace_set.run_id)
    orphaned = HumanScorerProvenanceStorageCoordinator(
        _ProvenanceLookupFake(
            value=create_human_scorer_provenance(trace_set.run_id, _principal()).document_bytes
        ),  # type: ignore[arg-type]
        _CompletedLookupFake(absent_completed),  # type: ignore[arg-type]
    ).get(trace_set.run_id)

    assert isinstance(absent, HumanScorerProvenanceNotFound)
    for result, reason in (
        (invalid, "invalid_stored_evidence"),
        (unavailable, "storage_unavailable"),
        (orphaned, "invalid_stored_evidence"),
    ):
        assert isinstance(result, HumanScorerProvenanceStorageFailure)
        assert result.reason.value == reason
        assert "secret" not in result.model_dump_json()


def test_invalid_run_id_is_refused_before_any_lookup() -> None:
    raw = _ProvenanceLookupFake()
    completed = _CompletedLookupFake(None)

    result = HumanScorerProvenanceStorageCoordinator(
        raw,  # type: ignore[arg-type]
        completed,  # type: ignore[arg-type]
    ).get("../not-a-run")

    assert isinstance(result, HumanScorerProvenanceStorageFailure)
    assert result.reason.value == "invalid_run_id"
    assert raw.calls == completed.calls == 0
