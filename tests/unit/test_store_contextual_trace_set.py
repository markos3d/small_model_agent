import json
from pathlib import Path

import pytest

from smc.application.ports.contextual_trace_set_document_storage import (
    ContextualTraceSetInvalidStoredEvidenceError,
)
from smc.application.serialize_contextual_baseline_trace_set_json import (
    DeterministicContextualTraceSetJsonSerializer,
)
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    GetContextualTraceSetRequest,
    StoreContextualTraceSetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_baseline_trace_set import ContextualBaselineTraceSet
from smc.domain.contextual_baseline_trace_set_json import ContextualTraceSetJsonDocument
from smc.domain.contextual_trace_storage import (
    ContextualTraceSetFound,
    ContextualTraceSetNotFound,
    ContextualTraceSetStored,
    ContextualTraceStorageFailure,
    ContextualTraceStorageFailureReason,
)
from tests.unit.test_contextual_baseline_trace_set_json import (
    _contextual_trace_set,
    _trace_set,
)


class _Storage:
    def __init__(self) -> None:
        self.documents: dict[tuple[BenchmarkBaselineIdentity, str], bytes] = {}
        self.failure: Exception | None = None

    def create(
        self,
        baseline_identity: BenchmarkBaselineIdentity,
        run_id: str,
        document_bytes: bytes,
    ) -> bytes | None:
        if self.failure is not None:
            raise self.failure
        key = baseline_identity, run_id
        if key in self.documents:
            return self.documents[key]
        self.documents[key] = document_bytes
        return None

    def get(self, baseline_identity: BenchmarkBaselineIdentity, run_id: str) -> bytes | None:
        if self.failure is not None:
            raise self.failure
        return self.documents.get((baseline_identity, run_id))


def _bytes(trace_set: ContextualBaselineTraceSet) -> bytes:
    document = DeterministicContextualTraceSetJsonSerializer().serialize(trace_set)
    assert isinstance(document, ContextualTraceSetJsonDocument)
    return document.text.encode()


def test_store_is_immutable_and_byte_equal_repeats_are_idempotent(tmp_path: Path) -> None:
    storage = _Storage()
    coordinator = ContextualTraceSetStorageCoordinator(storage)
    trace_set = _trace_set(tmp_path)
    request = StoreContextualTraceSetRequest(trace_set=trace_set)

    created = coordinator.store(request)
    repeated = coordinator.store(request)

    assert isinstance(created, ContextualTraceSetStored)
    assert isinstance(repeated, ContextualTraceSetStored)
    assert created.source_trace_set is trace_set
    assert storage.documents[(BenchmarkBaselineIdentity.AGENTS_MD, trace_set.run_id)] == (
        _bytes(trace_set)
    )


def test_valid_conflict_is_not_replaced_and_invalid_content_takes_precedence(
    tmp_path: Path,
) -> None:
    storage = _Storage()
    coordinator = ContextualTraceSetStorageCoordinator(storage)
    trace_set = _trace_set(tmp_path)
    key = BenchmarkBaselineIdentity.AGENTS_MD, trace_set.run_id
    canonical = _bytes(trace_set)
    value = json.loads(canonical)
    value["task_traces"][0]["invocation_result"]["output_text"] = "Divergent output"
    variant = (
        json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n"
    ).encode()
    assert variant != canonical
    storage.documents[key] = variant

    conflict = coordinator.store(StoreContextualTraceSetRequest(trace_set=trace_set))
    assert isinstance(conflict, ContextualTraceStorageFailure)
    assert conflict.reason is ContextualTraceStorageFailureReason.ALREADY_EXISTS
    assert storage.documents[key] == variant

    storage.documents[key] = b"not canonical\n"
    invalid = coordinator.store(StoreContextualTraceSetRequest(trace_set=trace_set))
    assert isinstance(invalid, ContextualTraceStorageFailure)
    assert invalid.reason is ContextualTraceStorageFailureReason.INVALID_STORED_EVIDENCE


@pytest.mark.parametrize(
    "baseline",
    (
        BenchmarkBaselineIdentity.AGENTS_MD,
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES,
        BenchmarkBaselineIdentity.SMC_CONTEXT_PACKET,
    ),
)
def test_get_returns_typed_decoded_evidence_for_each_contextual_identity(
    tmp_path: Path, baseline: BenchmarkBaselineIdentity
) -> None:
    agents_path = tmp_path / "agents"
    agents_path.mkdir()
    trace_set = (
        _trace_set(agents_path)
        if baseline is BenchmarkBaselineIdentity.AGENTS_MD
        else _contextual_trace_set(tmp_path / baseline.value, baseline)
    )
    storage = _Storage()
    storage.documents[(baseline, trace_set.run_id)] = _bytes(trace_set)

    result = ContextualTraceSetStorageCoordinator(storage).get(
        GetContextualTraceSetRequest(baseline_identity=baseline, run_id=trace_set.run_id)
    )

    assert isinstance(result, ContextualTraceSetFound)
    assert result.baseline_identity is baseline
    assert result.run_id == trace_set.run_id
    assert result.source_decoding.document_bytes == _bytes(trace_set)


def test_absence_invalid_stored_marker_and_operational_failure_are_closed(
    tmp_path: Path,
) -> None:
    storage = _Storage()
    coordinator = ContextualTraceSetStorageCoordinator(storage)
    request = GetContextualTraceSetRequest(
        baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD, run_id="missing-run"
    )
    assert isinstance(coordinator.get(request), ContextualTraceSetNotFound)

    storage.failure = ContextualTraceSetInvalidStoredEvidenceError()
    invalid = coordinator.get(request)
    assert isinstance(invalid, ContextualTraceStorageFailure)
    assert invalid.reason is ContextualTraceStorageFailureReason.INVALID_STORED_EVIDENCE

    storage.failure = RuntimeError("must not escape")
    unavailable = coordinator.get(request)
    assert isinstance(unavailable, ContextualTraceStorageFailure)
    assert unavailable.reason is ContextualTraceStorageFailureReason.STORAGE_UNAVAILABLE
    assert set(unavailable.model_dump()) == {
        "format_identity",
        "outcome",
        "baseline_identity",
        "run_id",
        "reason",
    }


def test_user_prompt_only_is_rejected_before_storage_access() -> None:
    with pytest.raises(ValueError, match="baseline B, C, or D"):
        GetContextualTraceSetRequest(
            baseline_identity=BenchmarkBaselineIdentity.USER_PROMPT_ONLY,
            run_id="run-1",
        )
