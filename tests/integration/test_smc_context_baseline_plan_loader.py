from pathlib import Path

from smc.adapters.filesystem.smc_context_baseline_plan_loader import (
    ExplicitPathSmcContextBaselinePlanLoader,
)
from smc.domain.smc_context_baseline_plan import (
    CANONICAL_SMC_CONTEXT_BASELINE_PLAN_V1,
    SmcContextBaselinePlan,
    SmcContextBaselinePlanDecodingSuccess,
    SmcContextBaselinePlanEntry,
    SmcContextBaselinePlanLoadFailure,
    SmcContextBaselinePlanLoadFailureReason,
    SmcContextBaselinePlanLoadSuccess,
    canonical_smc_context_baseline_plan_json_text,
)


def _document() -> str:
    plan = SmcContextBaselinePlan(
        format_identity=CANONICAL_SMC_CONTEXT_BASELINE_PLAN_V1,
        suite_id="suite",
        tasks=(
            SmcContextBaselinePlanEntry(
                task_id="task",
                repository_version="1" * 40,
                task_intents=("modify",),
                project_stack_versions=({"stack": "angular", "version": "21"},),
                maximum_included_candidates=1,
                maximum_tokens=100,
                model_output_reserve_tokens=10,
            ),
        ),
    )
    return canonical_smc_context_baseline_plan_json_text(plan)


def test_loader_preserves_exact_document_and_decoder_bytes(tmp_path: Path) -> None:
    path = tmp_path / "plan.json"
    path.write_text(_document(), encoding="utf-8", newline="")

    result = ExplicitPathSmcContextBaselinePlanLoader().load(path)

    assert isinstance(result, SmcContextBaselinePlanLoadSuccess)
    assert isinstance(result.decoding_result, SmcContextBaselinePlanDecodingSuccess)
    assert result.decoding_result.document_bytes is result.document_bytes


def test_loader_reports_missing_file_without_exception_detail(tmp_path: Path) -> None:
    result = ExplicitPathSmcContextBaselinePlanLoader().load(tmp_path / "missing.json")

    assert isinstance(result, SmcContextBaselinePlanLoadFailure)
    assert result.reason is SmcContextBaselinePlanLoadFailureReason.MISSING_FILE
