from __future__ import annotations

from smc.application.produce_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetProducer,
)
from smc.application.store_user_prompt_only_trace_set import (
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetJsonDocument,
    UserPromptOnlyHumanScoringSheetProductionFailure,
    UserPromptOnlyHumanScoringSheetProductionFailureReason,
)
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetNotFound,
    UserPromptOnlyTraceStorageFailure,
    UserPromptOnlyTraceStorageFailureReason,
)
from tests.unit.test_store_user_prompt_only_trace_set import _TraceSetStorageFake
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_producer_reads_once_and_preserves_the_found_trace_set() -> None:
    trace_set = _trace_set()
    storage = _TraceSetStorageFake(values={trace_set.run_id: trace_set})
    producer = UserPromptOnlyHumanScoringSheetProducer(
        UserPromptOnlyTraceSetStorageCoordinator(storage)
    )

    result = producer.produce(trace_set.run_id)

    assert isinstance(result, UserPromptOnlyHumanScoringSheetJsonDocument)
    assert result.source_trace_set is trace_set
    assert result.text.count('"task_id"') == len(trace_set.traces)


def test_producer_refuses_invalid_run_id_before_storage_access() -> None:
    storage = _TraceSetStorageFake(fail_get=True)
    producer = UserPromptOnlyHumanScoringSheetProducer(
        UserPromptOnlyTraceSetStorageCoordinator(storage)
    )

    result = producer.produce(" invalid")

    assert isinstance(result, UserPromptOnlyHumanScoringSheetProductionFailure)
    assert result.reason is UserPromptOnlyHumanScoringSheetProductionFailureReason.INVALID_RUN_ID
    assert result.run_id == " invalid"


def test_producer_passes_closed_lookup_results_through_unchanged() -> None:
    missing_producer = UserPromptOnlyHumanScoringSheetProducer(
        UserPromptOnlyTraceSetStorageCoordinator(_TraceSetStorageFake())
    )
    failing_producer = UserPromptOnlyHumanScoringSheetProducer(
        UserPromptOnlyTraceSetStorageCoordinator(_TraceSetStorageFake(fail_get=True))
    )

    missing = missing_producer.produce("suite-run-404")
    failure = failing_producer.produce("suite-run-001")

    assert isinstance(missing, UserPromptOnlyTraceSetNotFound)
    assert missing.run_id == "suite-run-404"
    assert isinstance(failure, UserPromptOnlyTraceStorageFailure)
    assert failure.reason is UserPromptOnlyTraceStorageFailureReason.STORAGE_UNAVAILABLE
