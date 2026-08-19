from pathlib import Path

from smc.adapters.runners.openai_compatible_contextual_baseline_runner import (
    OpenAiCompatibleContextualBaselineRunner,
)
from smc.application.execute_contextual_baseline_run import ContextualBaselineRunExecutor
from smc.domain.contextual_baseline_execution_attempt_set import (
    ContextualBaselineTaskExecutionAttempt,
)
from smc.domain.contextual_baseline_invocation_result import (
    ContextualBaselineInvocationSuccess,
)
from smc.domain.contextual_baseline_runtime_observation import (
    CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_V1,
    ContextualBaselineRuntimeObservation,
)
from tests.unit.test_openai_compatible_contextual_baseline_runner import _run_specification
from tests.unit.test_openai_compatible_user_prompt_only_runner import (
    RecordingTransport,
    _completion_document,
    _configuration,
    _response,
)


def test_contextual_invocation_and_taken_evidence_form_one_observation(
    tmp_path: Path,
) -> None:
    specification = _run_specification(tmp_path)
    runner = OpenAiCompatibleContextualBaselineRunner(
        _configuration(), RecordingTransport(_response(_completion_document()))
    )
    result = ContextualBaselineRunExecutor(runner).execute(specification)
    assert isinstance(result, ContextualBaselineInvocationSuccess)
    evidence = runner.take_invocation_evidence()
    attempt = ContextualBaselineTaskExecutionAttempt(
        task_id=specification.source_preparation.source_preparation.selected_task.task_id,
        invocation_result=result,
    )

    observation = ContextualBaselineRuntimeObservation(
        format_identity=CANONICAL_CONTEXTUAL_BASELINE_RUNTIME_OBSERVATION_V1,
        source_attempt=attempt,
        runtime_evidence=evidence.runtime_evidence,
        elapsed_time_evidence=evidence.elapsed_time_evidence,
        token_count_evidence=evidence.token_count_evidence,
        termination_evidence=evidence.termination_evidence,
    )

    assert observation.source_attempt is attempt
    assert observation.source_attempt.invocation_result is result
    assert observation.runtime_evidence is evidence.runtime_evidence
