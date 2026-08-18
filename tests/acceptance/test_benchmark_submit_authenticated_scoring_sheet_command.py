from __future__ import annotations

import hashlib
import json
from pathlib import Path

from typer.testing import CliRunner

from smc.adapters.persistence.sqlite_user_prompt_only_completed_human_scoring_sheet_store import (
    SQLiteUserPromptOnlyCompletedHumanScoringSheetStore,
)
from smc.adapters.persistence.sqlite_user_prompt_only_trace_set_store import (
    SQLiteUserPromptOnlyTraceSetStore,
)
from smc.application.store_user_prompt_only_trace_set import (
    StoreUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.cli.main import app
from tests.unit.test_store_user_prompt_only_completed_human_scoring_sheet import (
    _completed_sheet,
)
from tests.unit.test_user_prompt_only_trace_set import _trace_set

runner = CliRunner()


def _workspace(tmp_path: Path, proof: bytes) -> tuple[Path, Path]:
    initialized = runner.invoke(app, ["init", str(tmp_path)])
    assert initialized.exit_code == 0, initialized.stdout
    stored = UserPromptOnlyTraceSetStorageCoordinator(
        SQLiteUserPromptOnlyTraceSetStore(tmp_path / ".smc/benchmark-traces.db")
    ).store(StoreUserPromptOnlyTraceSetRequest(trace_set=_trace_set()))
    assert stored.outcome.value == "stored"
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
    proof_path = tmp_path / "scorer-proof"
    proof_path.write_bytes(proof)
    sheet_path = tmp_path / "completed.json"
    sheet_path.write_bytes(_completed_sheet(_trace_set()).document_bytes)
    return proof_path, sheet_path


def test_command_authenticates_before_storing_without_disclosing_principal(tmp_path: Path) -> None:
    proof = b"one scorer controlled opaque bearer proof"
    proof_path, sheet_path = _workspace(tmp_path, proof)

    result = runner.invoke(
        app,
        [
            "benchmark",
            "submit-authenticated-scoring-sheet",
            str(tmp_path),
            "--sheet",
            str(sheet_path),
            "--authentication-proof",
            str(proof_path),
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 0, result.stdout
    assert json.loads(result.stdout) == {
        "command": "benchmark submit-authenticated-scoring-sheet",
        "run_id": "suite-run-001",
        "sheet_path": str(sheet_path),
        "status": "authenticated",
        "task_count": 2,
    }
    assert "scorer-001" not in result.stdout
    assert "local-benchmark-team" not in result.stdout
    assert str(proof_path) not in result.stdout


def test_authentication_failure_prevents_write_and_sanitizes_proof(tmp_path: Path) -> None:
    proof_path, sheet_path = _workspace(tmp_path, b"one scorer controlled opaque bearer proof")
    proof_path.write_bytes(b"wrong but still sufficiently long opaque bearer proof")

    result = runner.invoke(
        app,
        [
            "benchmark",
            "submit-authenticated-scoring-sheet",
            str(tmp_path),
            "--sheet",
            str(sheet_path),
            "--authentication-proof",
            str(proof_path),
            "--format",
            "json",
        ],
    )

    assert result.exit_code == 12
    assert json.loads(result.stdout)["reason"] == "authentication_failed"
    assert str(proof_path) not in result.stdout
    assert "wrong but" not in result.stdout
    assert (
        SQLiteUserPromptOnlyCompletedHumanScoringSheetStore(
            tmp_path / ".smc/benchmark-traces.db"
        ).get("suite-run-001")
        is None
    )
