from pathlib import Path

from smc.application.build_contextual_baseline_trace_set import (
    DeterministicContextualBaselineTraceSetBuilder,
)
from smc.domain.contextual_baseline_trace_set import ContextualBaselineTraceSet
from tests.unit.test_contextual_baseline_trace_set import _observations


def test_complete_contextual_observations_become_one_run_owned_trace_set(
    tmp_path: Path,
) -> None:
    result = DeterministicContextualBaselineTraceSetBuilder().build(
        "acceptance-agents-run", _observations(tmp_path)
    )

    assert isinstance(result, ContextualBaselineTraceSet)
    assert all(trace.run_id == result.run_id for trace in result.traces)
