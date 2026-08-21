from pathlib import Path

from smc.application.aggregate_contextual_human_scores import ContextualHumanScoreAggregator
from smc.application.contextual_human_scoring import ContextualHumanScoringSheetIngestor
from smc.application.produce_contextual_human_scoring_report import (
    ContextualHumanScoringReportProducer,
)
from smc.application.store_contextual_human_scoring import (
    ContextualHumanScoringStorageCoordinator,
    StoreAuthenticatedContextualHumanScoringSheetRequest,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_score_aggregation import ContextualHumanScoreAggregation
from smc.domain.contextual_human_scoring_report import ContextualHumanScoringReport
from smc.domain.contextual_human_scoring_sheet import ContextualCompletedHumanScoringSheet
from tests.unit.test_contextual_human_scoring import _completed, _coordinator
from tests.unit.test_human_scorer_provenance import _principal


class _HumanStorage:
    def __init__(self) -> None:
        self.documents: dict[tuple[BenchmarkBaselineIdentity, str], tuple[bytes, bytes]] = {}

    def create(
        self,
        baseline_identity: BenchmarkBaselineIdentity,
        run_id: str,
        completed_sheet_document_bytes: bytes,
        provenance_document_bytes: bytes,
    ) -> tuple[bytes | None, bytes | None] | None:
        key = baseline_identity, run_id
        if key in self.documents:
            return self.documents[key]
        self.documents[key] = completed_sheet_document_bytes, provenance_document_bytes
        return None

    def get(
        self, baseline_identity: BenchmarkBaselineIdentity, run_id: str
    ) -> tuple[bytes | None, bytes | None]:
        return self.documents.get((baseline_identity, run_id), (None, None))


def _stored_coordinator(
    tmp_path: Path,
) -> tuple[ContextualHumanScoringStorageCoordinator, str]:
    trace_storage, run_id = _coordinator(tmp_path)
    ingestor = ContextualHumanScoringSheetIngestor(trace_storage)
    from smc.application.contextual_human_scoring import ContextualHumanScoringSheetProducer
    from smc.domain.contextual_human_scoring_sheet import ContextualHumanScoringSheetJsonDocument

    produced = ContextualHumanScoringSheetProducer(trace_storage).produce(
        BenchmarkBaselineIdentity.AGENTS_MD, run_id
    )
    assert isinstance(produced, ContextualHumanScoringSheetJsonDocument)
    completed = ingestor.ingest(BenchmarkBaselineIdentity.AGENTS_MD, _completed(produced))
    assert isinstance(completed, ContextualCompletedHumanScoringSheet)
    coordinator = ContextualHumanScoringStorageCoordinator(_HumanStorage(), ingestor)
    coordinator.store_authenticated(
        StoreAuthenticatedContextualHumanScoringSheetRequest(
            completed_sheet=completed, authenticated_principal=_principal()
        )
    )
    return coordinator, run_id


def test_contextual_report_retains_scores_without_provenance(tmp_path: Path) -> None:
    storage, run_id = _stored_coordinator(tmp_path)

    result = ContextualHumanScoringReportProducer(storage).produce(
        BenchmarkBaselineIdentity.AGENTS_MD, run_id
    )

    assert isinstance(result, ContextualHumanScoringReport)
    assert result.baseline_identity is BenchmarkBaselineIdentity.AGENTS_MD
    assert [item.task_id for item in result.task_scores] == [
        "customer-filtering",
        "invoice-query",
    ]
    assert result.task_scores[0].scores.task_understanding == 4
    assert "scorer" not in str(result.model_dump(exclude={"source_completed_sheet"}))


def test_contextual_aggregation_uses_exact_unreduced_denominators(tmp_path: Path) -> None:
    storage, run_id = _stored_coordinator(tmp_path)

    result = ContextualHumanScoreAggregator(storage).aggregate(
        BenchmarkBaselineIdentity.AGENTS_MD, run_id
    )

    assert isinstance(result, ContextualHumanScoreAggregation)
    assert result.task_count == 2
    assert [(item.earned_score, item.possible_score) for item in result.rubric_aggregations] == [
        (8, 8),
        (6, 8),
        (4, 8),
        (8, 8),
        (6, 8),
        (4, 8),
    ]
    assert result.cross_rubric_aggregation.earned_score == 36
    assert result.cross_rubric_aggregation.possible_score == 48
