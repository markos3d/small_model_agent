"""Execute one canonical contextual baseline run through an injected runner."""

from __future__ import annotations

from smc.application.ports.contextual_baseline_runner import (
    ContextualBaselineRunnerPort,
    ContextualBaselineRunnerResponse,
)
from smc.application.prepare_contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationResult,
)
from smc.domain.contextual_baseline_invocation_result import (
    CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1,
    ContextualBaselineInvocationFailure,
    ContextualBaselineInvocationFailureReason,
    ContextualBaselineInvocationOutcome,
    ContextualBaselineInvocationSuccess,
)
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)

type ContextualBaselineInvocationResult = (
    ContextualBaselineInvocationSuccess
    | ContextualBaselineInvocationFailure
    | ContextualBaselineRunSpecificationResult
)


class ContextualBaselineRunExecutor:
    def __init__(self, runner: ContextualBaselineRunnerPort) -> None:
        self._runner = runner

    def execute(
        self,
        run_specification: ContextualBaselineRunSpecificationResult,
    ) -> ContextualBaselineInvocationResult:
        if not isinstance(run_specification, ContextualBaselineRunSpecificationSuccess):
            return run_specification
        try:
            response = self._runner.invoke(run_specification)
        except Exception:
            return _failure(
                run_specification,
                ContextualBaselineInvocationFailureReason.RUNNER_EXCEPTION,
            )
        reason = _validate_response(response, run_specification)
        if reason is not None:
            return _failure(run_specification, reason)
        assert isinstance(response.output_text, str) and response.output_text
        return ContextualBaselineInvocationSuccess(
            format_identity=CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1,
            outcome=ContextualBaselineInvocationOutcome.SUCCEEDED,
            source_run_specification=run_specification,
            output_text=response.output_text,
        )


def _validate_response(
    response: ContextualBaselineRunnerResponse,
    source: ContextualBaselineRunSpecificationSuccess,
) -> ContextualBaselineInvocationFailureReason | None:
    if response.source_run_specification is not source:
        return ContextualBaselineInvocationFailureReason.INCONSISTENT_RUN_SPECIFICATION
    if response.output_text is None:
        return ContextualBaselineInvocationFailureReason.MISSING_OUTPUT
    if not isinstance(response.output_text, str):
        return ContextualBaselineInvocationFailureReason.INVALID_OUTPUT
    if not response.output_text:
        return ContextualBaselineInvocationFailureReason.EMPTY_OUTPUT
    return None


def _failure(
    source: ContextualBaselineRunSpecificationSuccess,
    reason: ContextualBaselineInvocationFailureReason,
) -> ContextualBaselineInvocationFailure:
    return ContextualBaselineInvocationFailure(
        format_identity=CANONICAL_CONTEXTUAL_BASELINE_INVOCATION_RESULT_V1,
        outcome=ContextualBaselineInvocationOutcome.FAILED,
        reason=reason,
        source_run_specification=source,
    )
