from pathlib import Path

from smc.adapters.runners.openai_compatible_contextual_baseline_runner import (
    OpenAiCompatibleContextualBaselineRunner,
)
from smc.application.execute_contextual_baseline_run import ContextualBaselineRunExecutor
from smc.domain.contextual_baseline_invocation_result import (
    ContextualBaselineInvocationSuccess,
)
from tests.unit.test_openai_compatible_contextual_baseline_runner import _run_specification
from tests.unit.test_openai_compatible_user_prompt_only_runner import (
    RecordingTransport,
    _completion_document,
    _configuration,
    _response,
)


def test_contextual_spec_crosses_adapter_boundary_into_additive_result(tmp_path: Path) -> None:
    specification = _run_specification(tmp_path)
    runner = OpenAiCompatibleContextualBaselineRunner(
        _configuration(), RecordingTransport(_response(_completion_document()))
    )

    result = ContextualBaselineRunExecutor(runner).execute(specification)

    assert isinstance(result, ContextualBaselineInvocationSuccess)
    assert result.source_run_specification is specification
    assert result.output_text == "A deterministic answer.\n"
    assert runner.take_invocation_evidence().runtime_evidence is not None
