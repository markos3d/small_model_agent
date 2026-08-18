import hashlib
import json
from pathlib import Path

from smc.adapters.authentication.local_registry import LocalRegistryHumanScorerAuthenticator
from smc.adapters.filesystem.completed_human_scoring_sheet_json_loader import (
    ExplicitPathCompletedHumanScoringSheetJsonLoader,
)
from smc.adapters.persistence.sqlite_human_scorer_provenance_store import (
    SQLiteHumanScorerProvenanceStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.ingest_user_prompt_only_human_scoring_sheet import (
    UserPromptOnlyHumanScoringSheetIngestor,
)
from smc.application.store_human_scorer_provenance import (
    AtomicHumanScorerProvenanceStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.application.submit_authenticated_human_scoring_sheet import (
    AtomicAuthenticatedHumanScoringSheetSubmissionCoordinator,
    AuthenticatedHumanScoringSheetSubmissionCoordinator,
)
from smc.domain.human_scorer_authentication import (
    AuthenticatedHumanScoringSheetSubmissionSuccess,
)
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set


def test_authenticated_principal_binds_to_complete_sheet_before_sqlite_write(
    tmp_path: Path,
) -> None:
    database = tmp_path / "benchmark.db"
    trace_adapter = SQLiteUserPromptOnlyTraceSetStore(database)
    trace_adapter.initialize()
    completed_adapter = SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(database)
    trace_storage = UserPromptOnlyTraceSetStorageCoordinator(trace_adapter)
    trace_set = _trace_set()
    assert (
        trace_storage.store(StoreUserPromptOnlyTraceSetRequest(trace_set=trace_set)).outcome.value
        == "stored"
    )

    proof = b"one scorer controlled opaque bearer proof"
    proof_path = tmp_path / "proof"
    proof_path.write_bytes(proof)
    registry_path = tmp_path / "registry.json"
    registry_path.write_text(
        json.dumps(
            {
                "format_identity": {
                    "name": "local_human_scorer_authentication_registry",
                    "version": 1,
                },
                "issuer_id": "local-benchmark-team",
                "principals": [
                    {
                        "principal_id": "scorer-001",
                        "proof_sha256": hashlib.sha256(proof).hexdigest(),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    sheet_path = tmp_path / "completed.json"
    sheet_path.write_bytes(_completed_sheet(trace_set).document_bytes)

    provenance_adapter = SQLiteHumanScorerProvenanceStore(database)

    def submission() -> AtomicAuthenticatedHumanScoringSheetSubmissionCoordinator:
        ingestor = UserPromptOnlyHumanScoringSheetIngestor(trace_storage)
        return AtomicAuthenticatedHumanScoringSheetSubmissionCoordinator(
            ingestor,
            AtomicHumanScorerProvenanceStorageCoordinator(
                provenance_adapter,
                ingestor,
            ),
        )

    result = AuthenticatedHumanScoringSheetSubmissionCoordinator(
        LocalRegistryHumanScorerAuthenticator(registry_path),
        submission,
    ).submit(
        proof_path,
        lambda: ExplicitPathCompletedHumanScoringSheetJsonLoader().load(sheet_path),
    )

    assert isinstance(result, AuthenticatedHumanScoringSheetSubmissionSuccess)
    assert result.authenticated_principal.principal_id == "scorer-001"
    assert len(result.stored_result.completed_sheet.task_scores) == 2
    assert completed_adapter.get(trace_set.run_id) == _completed_sheet(trace_set).document_bytes
    provenance_bytes = provenance_adapter.get(trace_set.run_id)
    assert provenance_bytes is not None
    assert b'"issuer_id":"local-benchmark-team"' in provenance_bytes
    assert b'"principal_id":"scorer-001"' in provenance_bytes
