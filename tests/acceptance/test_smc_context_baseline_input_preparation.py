from pathlib import Path

from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from tests.unit.test_prepare_smc_context_baseline_input import _evidence, _preparer


def test_plan_driven_phase4_json_is_the_exact_smc_baseline_input(tmp_path: Path) -> None:
    result = _preparer().prepare(*_evidence(tmp_path))

    assert isinstance(result, SmcContextBaselineInputPreparationSuccess)
    assert result.baseline_input.startswith('{"task":')
    assert result.repository_revision == "c" * 40
    assert result.selected_entry.maximum_tokens == 10_000
