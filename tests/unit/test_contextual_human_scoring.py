import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from smc.application.contextual_human_scoring import (
    ContextualHumanScoringSheetIngestor,
    ContextualHumanScoringSheetProducer,
)
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    StoreContextualTraceSetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import (
    ContextualCompletedHumanScoringSheet,
    ContextualHumanRubricScores,
    ContextualHumanScoringSheetDecodingFailure,
    ContextualHumanScoringSheetDecodingFailureReason,
    ContextualHumanScoringSheetIngestionFailure,
    ContextualHumanScoringSheetIngestionFailureReason,
    ContextualHumanScoringSheetJsonDocument,
)
from tests.unit.test_contextual_baseline_trace_set_json import _trace_set
from tests.unit.test_store_contextual_trace_set import _Storage


def _coordinator(tmp_path: Path) -> tuple[ContextualTraceSetStorageCoordinator, str]:
    coordinator = ContextualTraceSetStorageCoordinator(_Storage())
    trace_set = _trace_set(tmp_path)
    coordinator.store(StoreContextualTraceSetRequest(trace_set=trace_set))
    return coordinator, trace_set.run_id


def _completed(document: ContextualHumanScoringSheetJsonDocument) -> bytes:
    value = json.loads(document.text)
    for item in value["task_scoring_items"]:
        item["scores"] = {
            "task_understanding": 4,
            "selected_files": 3,
            "selected_patterns": 2,
            "rule_compliance": 4,
            "plan_feasibility": 3,
            "risk_awareness": 2,
        }
    return (json.dumps(value, ensure_ascii=True, indent=2) + "\n").encode()


def test_produces_path_free_sheet_and_ingests_exact_completed_bytes(tmp_path: Path) -> None:
    storage, run_id = _coordinator(tmp_path)
    producer = ContextualHumanScoringSheetProducer(storage)

    produced = producer.produce(BenchmarkBaselineIdentity.AGENTS_MD, run_id)

    assert isinstance(produced, ContextualHumanScoringSheetJsonDocument)
    value = json.loads(produced.text)
    assert value["baseline_identity"] == "agents_md"
    assert value["task_scoring_items"][0]["scores"]["task_understanding"] is None
    assert "input_evidence" not in produced.text
    assert "runtime_observation" not in produced.text
    assert "source_path" not in produced.text

    completed_bytes = _completed(produced)
    ingested = ContextualHumanScoringSheetIngestor(storage).ingest(
        BenchmarkBaselineIdentity.AGENTS_MD, completed_bytes
    )
    assert isinstance(ingested, ContextualCompletedHumanScoringSheet)
    assert ingested.document_bytes == completed_bytes
    assert ingested.source_trace_document == produced.source_trace_document
    assert ingested.source_trace_document.document_bytes == (
        produced.source_trace_document.document_bytes
    )
    assert ingested.task_scores[0].scores.task_understanding == 4


def test_decoder_rejects_duplicate_and_noncanonical_documents(tmp_path: Path) -> None:
    storage, run_id = _coordinator(tmp_path)
    produced = ContextualHumanScoringSheetProducer(storage).produce(
        BenchmarkBaselineIdentity.AGENTS_MD, run_id
    )
    assert isinstance(produced, ContextualHumanScoringSheetJsonDocument)
    ingestor = ContextualHumanScoringSheetIngestor(storage)

    duplicate = ingestor.ingest(
        BenchmarkBaselineIdentity.AGENTS_MD,
        produced.text.encode().replace(b'"run_id":', b'"run_id":"x","run_id":', 1),
    )
    noncanonical = ingestor.ingest(
        BenchmarkBaselineIdentity.AGENTS_MD,
        produced.text.replace(": ", ":", 1).encode(),
    )

    assert isinstance(duplicate, ContextualHumanScoringSheetDecodingFailure)
    assert duplicate.reason is (
        ContextualHumanScoringSheetDecodingFailureReason.DUPLICATE_JSON_OBJECT_KEY
    )
    assert isinstance(noncanonical, ContextualHumanScoringSheetDecodingFailure)
    assert (
        noncanonical.reason
        is ContextualHumanScoringSheetDecodingFailureReason.NONCANONICAL_DOCUMENT
    )
    assert set(duplicate.model_dump()) == {"decoder_identity", "outcome", "reason"}


def test_incomplete_or_wrong_baseline_sheet_is_never_completed(tmp_path: Path) -> None:
    storage, run_id = _coordinator(tmp_path)
    produced = ContextualHumanScoringSheetProducer(storage).produce(
        BenchmarkBaselineIdentity.AGENTS_MD, run_id
    )
    assert isinstance(produced, ContextualHumanScoringSheetJsonDocument)
    ingestor = ContextualHumanScoringSheetIngestor(storage)

    incomplete = ingestor.ingest(BenchmarkBaselineIdentity.AGENTS_MD, produced.text.encode())
    wrong_baseline = ingestor.ingest(
        BenchmarkBaselineIdentity.MANUALLY_SELECTED_FILES, _completed(produced)
    )

    assert isinstance(incomplete, ContextualHumanScoringSheetIngestionFailure)
    assert incomplete.reason is ContextualHumanScoringSheetIngestionFailureReason.INCOMPLETE_SCORES
    assert isinstance(wrong_baseline, ContextualHumanScoringSheetIngestionFailure)
    assert wrong_baseline.reason is (
        ContextualHumanScoringSheetIngestionFailureReason.BASELINE_MISMATCH
    )
    assert not isinstance(incomplete, ContextualCompletedHumanScoringSheet)
    assert not isinstance(wrong_baseline, ContextualCompletedHumanScoringSheet)


def test_rubric_rejects_boolean_float_and_out_of_range_values() -> None:
    for value in (True, 1.0, -1, 5):
        with pytest.raises(ValidationError):
            ContextualHumanRubricScores(task_understanding=value)
