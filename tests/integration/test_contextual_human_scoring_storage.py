import json
import sqlite3
from pathlib import Path

from smc.adapters.persistence.sqlite_contextual_human_scoring_store import (
    SQLiteContextualHumanScoringStore,
)
from smc.adapters.persistence.sqlite_contextual_trace_set_document_store import (
    SQLiteContextualTraceSetDocumentStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    BENCHMARK_TRACE_SCHEMA_VERSION,
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.contextual_human_scoring import (
    ContextualHumanScoringSheetIngestor,
    ContextualHumanScoringSheetProducer,
)
from smc.application.store_contextual_human_scoring import (
    ContextualHumanScoringStorageCoordinator,
    GetContextualCompletedHumanScoringSheetRequest,
    StoreAuthenticatedContextualHumanScoringSheetRequest,
)
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    StoreContextualTraceSetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import (
    ContextualCompletedHumanScoringSheet,
    ContextualHumanScoringSheetJsonDocument,
)
from smc.domain.contextual_human_scoring_storage import (
    ContextualCompletedHumanScoringSheetFound,
    ContextualCompletedHumanScoringSheetStored,
)
from tests.unit.test_contextual_baseline_trace_set_json import _trace_set
from tests.unit.test_human_scorer_provenance import _principal


def _completed(document: ContextualHumanScoringSheetJsonDocument) -> bytes:
    value = json.loads(document.text)
    for item in value["task_scoring_items"]:
        item["scores"] = dict.fromkeys(item["scores"], 4)
    return (json.dumps(value, ensure_ascii=True, indent=2) + "\n").encode()


def test_schema_v5_and_atomic_baseline_owned_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "benchmark.db"
    SQLiteUserPromptOnlyTraceSetStore(path).initialize()
    baseline = BenchmarkBaselineIdentity.AGENTS_MD
    trace_storage = ContextualTraceSetStorageCoordinator(
        SQLiteContextualTraceSetDocumentStore(path)
    )
    trace_set = _trace_set(tmp_path)
    trace_storage.store(StoreContextualTraceSetRequest(trace_set=trace_set))
    producer = ContextualHumanScoringSheetProducer(trace_storage)
    document = producer.produce(baseline, trace_set.run_id)
    assert isinstance(document, ContextualHumanScoringSheetJsonDocument)
    ingestor = ContextualHumanScoringSheetIngestor(trace_storage)
    completed = ingestor.ingest(baseline, _completed(document))
    assert isinstance(completed, ContextualCompletedHumanScoringSheet)
    coordinator = ContextualHumanScoringStorageCoordinator(
        SQLiteContextualHumanScoringStore(path), ingestor
    )
    request = StoreAuthenticatedContextualHumanScoringSheetRequest(
        completed_sheet=completed, authenticated_principal=_principal()
    )

    created = coordinator.store_authenticated(request)
    repeated = coordinator.store_authenticated(request)
    found = coordinator.get(
        GetContextualCompletedHumanScoringSheetRequest(
            baseline_identity=baseline, run_id=trace_set.run_id
        )
    )
    provenance = coordinator.get_provenance(
        GetContextualCompletedHumanScoringSheetRequest(
            baseline_identity=baseline, run_id=trace_set.run_id
        )
    )

    assert isinstance(created, ContextualCompletedHumanScoringSheetStored)
    assert isinstance(repeated, ContextualCompletedHumanScoringSheetStored)
    assert isinstance(found, ContextualCompletedHumanScoringSheetFound)
    assert isinstance(provenance, tuple)
    assert provenance[1].baseline_identity is baseline
    assert provenance[1].scorer_identity.principal_id == _principal().principal_id
    with sqlite3.connect(path) as connection:
        versions = connection.execute(
            "SELECT version FROM schema_version ORDER BY version"
        ).fetchall()
        rows = connection.execute(
            "SELECT baseline_identity, run_id FROM contextual_completed_human_scoring_sheets"
        ).fetchall()
    assert [row[0] for row in versions] == list(range(1, BENCHMARK_TRACE_SCHEMA_VERSION + 1))
    assert rows == [(baseline.value, trace_set.run_id)]


def test_second_insert_failure_rolls_back_contextual_sheet(tmp_path: Path) -> None:
    path = tmp_path / "benchmark.db"
    SQLiteUserPromptOnlyTraceSetStore(path).initialize()
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TRIGGER reject_contextual_provenance BEFORE INSERT ON "
            "contextual_human_scorer_provenance BEGIN SELECT RAISE(ABORT, 'reject'); END"
        )
    store = SQLiteContextualHumanScoringStore(path)
    try:
        store.create(BenchmarkBaselineIdentity.AGENTS_MD, "run-1", b"sheet", b"provenance")
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("trigger must reject contextual provenance insertion")
    assert store.get(BenchmarkBaselineIdentity.AGENTS_MD, "run-1") == (None, None)
