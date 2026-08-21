import hashlib
import json
from pathlib import Path

from typer.testing import CliRunner

from smc.adapters.persistence.sqlite_contextual_trace_set_document_store import (
    SQLiteContextualTraceSetDocumentStore,
)
from smc.application.contextual_human_scoring import ContextualHumanScoringSheetProducer
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    StoreContextualTraceSetRequest,
)
from smc.cli.main import app
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.contextual_human_scoring_sheet import ContextualHumanScoringSheetJsonDocument
from tests.unit.test_contextual_baseline_trace_set_json import _trace_set

runner = CliRunner()


def _workspace(tmp_path: Path) -> tuple[str, Path, Path]:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0, initialized.stdout
    trace_set = _trace_set(tmp_path)
    trace_storage = ContextualTraceSetStorageCoordinator(
        SQLiteContextualTraceSetDocumentStore(tmp_path / ".smc/benchmark-traces.db")
    )
    trace_storage.store(StoreContextualTraceSetRequest(trace_set=trace_set))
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
