import hashlib
import json
from pathlib import Path

from typer.testing import CliRunner

from smc.adapters.persistence.sqlite_contextual_trace_set_document_store import (
    SQLiteContextualTraceSetDocumentStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.contextual_human_scoring import ContextualHumanScoringSheetProducer
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    StoreContextualTraceSetRequest,
)
from smc.application.store_user_prompt_only_completed_human_scoring_sheet import (
    StoreUserPromptOnlyCompletedHumanScoringSheetRequest,
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.cli.main import app
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import ContextualHumanScoringSheetJsonDocument
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
)
from smc.domain.user_prompt_only_trace_storage import UserPromptOnlyTraceSetStored
from tests.unit.test_build_and_store_user_prompt_only_trace_set import (
    _RecordingTraceSetStorageFake,
)
from tests.unit.test_contextual_baseline_trace_set_json import _trace_set
from tests.unit.test_execute_contextual_baseline_suite import _load as _contextual_load
from tests.unit.test_execute_user_prompt_only_suite import (
    _coordinator as _user_suite_coordinator,
)
from tests.unit.test_execute_user_prompt_only_suite import (
    _ScriptedEvidenceTakingRunner,
)
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet as _user_completed_sheet,
)

runner = CliRunner()


def _workspace(tmp_path: Path) -> tuple[str, Path, Path]:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0, initialized.stdout
    trace_set = _trace_set(tmp_path)
    trace_storage = ContextualTraceSetStorageCoordinator(
        SQLiteContextualTraceSetDocumentStore(tmp_path / ".smc/benchmark-traces.db")
    )
    trace_storage.store(StoreContextualTraceSetRequest(trace_set=trace_set))
    user_execution = _user_suite_coordinator(
        _ScriptedEvidenceTakingRunner(("First answer.\n", "Second answer.\n")),
        _RecordingTraceSetStorageFake(),
    ).execute(
        trace_set.run_id,
        _contextual_load(tmp_path),
        QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    )
    assert isinstance(user_execution, UserPromptOnlyTraceSetStored)
    user_trace = user_execution.source_trace_set
    user_trace_storage = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(tmp_path / ".smc/benchmark-traces.db")
    )
    user_trace_storage.store(StoreUserPromptOnlyTraceSetRequest(trace_set=user_trace))
    UserPromptOnlyCompletedHumanScoringSheetStorageCoordinator(
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(tmp_path / ".smc/benchmark-traces.db"),
        user_trace_storage,
    ).store(
        StoreUserPromptOnlyCompletedHumanScoringSheetRequest(
            completed_sheet=_user_completed_sheet(user_trace)
        )
    )
    document = ContextualHumanScoringSheetProducer(trace_storage).produce(
        BenchmarkBaselineIdentity.AGENTS_MD, trace_set.run_id
    )
    assert isinstance(document, ContextualHumanScoringSheetJsonDocument)
    value = json.loads(document.text)
    for item in value["task_scoring_items"]:
        item["scores"] = dict.fromkeys(item["scores"], 4)
    sheet_path = tmp_path / "contextual-completed.json"
    sheet_path.write_text(
        json.dumps(value, ensure_ascii=True, indent=2) + "\n",
        encoding="utf-8",
        newline="",
    )
    proof = b"one contextual scorer controlled opaque bearer proof"
    proof_path = tmp_path / "contextual-scorer-proof"
    proof_path.write_bytes(proof)
    registry_path = tmp_path / ".smc/human-scorer-authentication.json"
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
    return trace_set.run_id, sheet_path, proof_path


def test_contextual_sheet_submission_and_provenance_are_path_safe(tmp_path: Path) -> None:
    run_id, sheet_path, proof_path = _workspace(tmp_path)

    sheet = runner.invoke(
        app,
        [
            "benchmark",
            "scoring-sheet-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--run-id",
            run_id,
        ],
    )
    submitted = runner.invoke(
        app,
        [
            "benchmark",
            "submit-authenticated-scoring-sheet-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--sheet",
            str(sheet_path),
            "--authentication-proof",
            str(proof_path),
            "--format",
            "json",
        ],
    )
    provenance = runner.invoke(
        app,
        [
            "benchmark",
            "report-scorer-provenance-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--run-id",
            run_id,
            "--format",
            "json",
        ],
    )

    assert sheet.exit_code == 0, sheet.stderr
    assert json.loads(sheet.stdout)["baseline_identity"] == "agents_md"
    assert "input_evidence" not in sheet.stdout
    assert submitted.exit_code == 0, submitted.stdout
    assert json.loads(submitted.stdout) == {
        "baseline": "agents_md",
        "command": "benchmark submit-authenticated-scoring-sheet-contextual",
        "run_id": run_id,
        "status": "stored",
        "task_count": 2,
    }
    assert provenance.exit_code == 0, provenance.stdout
    reported = json.loads(provenance.stdout)["provenance"]
    assert reported["baseline_identity"] == "agents_md"
    assert reported["scorer_identity"]["principal_id"] == "scorer-001"
    assert str(sheet_path) not in submitted.stdout
    assert str(proof_path) not in submitted.stdout
    assert "one contextual scorer controlled opaque bearer proof" not in (
        submitted.stdout + provenance.stdout
    )


def test_contextual_authentication_failure_prevents_sheet_creation(tmp_path: Path) -> None:
    run_id, sheet_path, proof_path = _workspace(tmp_path)
    proof_path.write_bytes(b"wrong but sufficiently long contextual authentication proof")

    result = runner.invoke(
        app,
        [
            "benchmark",
            "submit-authenticated-scoring-sheet-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--sheet",
            str(sheet_path),
            "--authentication-proof",
            str(proof_path),
            "--format",
            "json",
        ],
    )
    report = runner.invoke(
        app,
        [
            "benchmark",
            "report-scorer-provenance-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--run-id",
            run_id,
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 12
    assert json.loads(result.stdout)["reason"] == "authentication_failed"
    assert report.exit_code == 13
    assert str(proof_path) not in result.stdout


def test_contextual_score_report_and_aggregation_are_score_only(tmp_path: Path) -> None:
    run_id, sheet_path, proof_path = _workspace(tmp_path)
    submitted = runner.invoke(
        app,
        [
            "benchmark",
            "submit-authenticated-scoring-sheet-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--sheet",
            str(sheet_path),
            "--authentication-proof",
            str(proof_path),
        ],
    )
    assert submitted.exit_code == 0, submitted.stdout

    report = runner.invoke(
        app,
        [
            "benchmark",
            "report-human-scores-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--run-id",
            run_id,
            "--format",
            "json",
        ],
    )
    aggregation = runner.invoke(
        app,
        [
            "benchmark",
            "aggregate-human-scores-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--run-id",
            run_id,
            "--format",
            "json",
        ],
    )

    assert report.exit_code == 0, report.stdout
    report_value = json.loads(report.stdout)["report"]
    assert report_value["baseline_identity"] == "agents_md"
    assert report_value["task_scores"][0]["scores"]["task_understanding"] == 4
    assert "scorer" not in report.stdout
    assert "prompt" not in report.stdout
    assert aggregation.exit_code == 0, aggregation.stdout
    aggregate_value = json.loads(aggregation.stdout)["aggregation"]
    assert aggregate_value["task_count"] == 2
    assert aggregate_value["rubric_aggregations"][0] == {
        "earned_score": 8,
        "possible_score": 8,
        "rubric": "task_understanding",
    }
    assert aggregate_value["cross_rubric_aggregation"] == {
        "earned_score": 48,
        "possible_score": 48,
    }
    assert "scorer" not in aggregation.stdout


def test_cross_baseline_comparison_supports_shared_run_id(tmp_path: Path) -> None:
    run_id, sheet_path, proof_path = _workspace(tmp_path)
    submitted = runner.invoke(
        app,
        [
            "benchmark",
            "submit-authenticated-scoring-sheet-contextual",
            str(tmp_path),
            "--baseline",
            "agents_md",
            "--sheet",
            str(sheet_path),
            "--authentication-proof",
            str(proof_path),
        ],
    )
    assert submitted.exit_code == 0, submitted.stdout
    options = [
        str(tmp_path),
        "--reference-baseline",
        "user_prompt_only",
        "--reference-run-id",
        run_id,
        "--candidate-baseline",
        "agents_md",
        "--candidate-run-id",
        run_id,
        "--format",
        "json",
    ]

    compared = runner.invoke(app, ["benchmark", "compare-human-scores-cross-baseline", *options])
    reported = runner.invoke(
        app,
        ["benchmark", "report-human-score-comparison-cross-baseline", *options],
    )

    assert compared.exit_code == 0, compared.stdout
    comparison = json.loads(compared.stdout)["comparison"]
    assert comparison["reference_source"] == {
        "baseline_identity": "user_prompt_only",
        "run_id": run_id,
    }
    assert comparison["candidate_source"] == {
        "baseline_identity": "agents_md",
        "run_id": run_id,
    }
    assert comparison["task_count"] == 2
    assert comparison["rubric_comparisons"][0]["difference"]["denominator"] == 8
    assert reported.exit_code == 0, reported.stdout
    assert json.loads(reported.stdout)["report"]["comparison"] == comparison
    assert "scorer" not in compared.stdout + reported.stdout
