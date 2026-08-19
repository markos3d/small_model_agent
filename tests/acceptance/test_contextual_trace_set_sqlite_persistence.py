from pathlib import Path

from smc.adapters.persistence.sqlite_contextual_trace_set_document_store import (
    SQLiteContextualTraceSetDocumentStore,
)
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    GetContextualTraceSetRequest,
    StoreContextualTraceSetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_trace_storage import (
    ContextualTraceSetFound,
    ContextualTraceSetStored,
)
from tests.unit.test_contextual_baseline_trace_set_json import _trace_set


def test_contextual_trace_set_is_stored_and_loaded_as_typed_evidence(
    tmp_path: Path,
) -> None:
    adapter = SQLiteContextualTraceSetDocumentStore(tmp_path / "benchmark-traces.db")
    adapter.initialize()
    coordinator = ContextualTraceSetStorageCoordinator(adapter)
    trace_set = _trace_set(tmp_path)

    stored = coordinator.store(StoreContextualTraceSetRequest(trace_set=trace_set))
    found = coordinator.get(
        GetContextualTraceSetRequest(
            baseline_identity=BenchmarkBaselineIdentity.AGENTS_MD,
            run_id=trace_set.run_id,
        )
    )

    assert isinstance(stored, ContextualTraceSetStored)
    assert stored.source_trace_set is trace_set
    assert isinstance(found, ContextualTraceSetFound)
    assert found.run_id == trace_set.run_id
    assert found.source_decoding.evidence.source_suite == (
        trace_set.source_observation_set.source_attempt_set.source_suite
    )
