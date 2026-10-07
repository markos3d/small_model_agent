"""Offline diagnostics over the existing four-baseline preparation contracts.

These projections are not canonical traces or evidence of model quality.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

from smc.application.ports.contextual_baseline_input_preparation import (
    ContextualBaselineInputPreparationPort,
)
from smc.application.prepare_benchmark_task import DeterministicBenchmarkTaskPreparer
from smc.application.prepare_contextual_baseline_run_specification import (
    DeterministicContextualBaselineRunSpecificationPreparer,
)
from smc.application.prepare_user_prompt_only_baseline_input import (
    DeterministicUserPromptOnlyBaselineInputPreparer,
)
from smc.application.prepare_user_prompt_only_run_specification import (
    DeterministicUserPromptOnlyRunSpecificationPreparer,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json_decoding import BenchmarkSuiteJsonDecodingSuccess
from smc.domain.benchmark_suite_json_loading import (
    BenchmarkSuiteJsonLoadFailure,
    BenchmarkSuiteJsonLoadSuccess,
)
from smc.domain.benchmark_task_preparation import BenchmarkTaskPreparationSuccess
from smc.domain.context_json_budget_response import ContextJsonBudgetExceededFailure
from smc.domain.contextual_baseline_run_specification import (
    ContextualBaselineRunSpecificationSuccess,
)
from smc.domain.smc_context_baseline_input_preparation import (
    SmcContextBaselineInputPreparationSuccess,
)
from smc.domain.user_prompt_only_run_specification import (
    QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION,
    UserPromptOnlyRunSpecificationSuccess,
)


@dataclass(frozen=True)
class PreflightInputUnavailable:
    reason: str


@dataclass(frozen=True)
class BenchmarkPreflightCheck:
    repetition: int
    baseline: BenchmarkBaselineIdentity
    task_id: str
    reason: str | None
    messages_sha256: str | None = None
    system_input_utf8_bytes: int | None = None
    context_estimated_tokens: int | None = None
    maximum_context_tokens: int | None = None


@dataclass(frozen=True)
class BenchmarkPreflightReport:
    suite_sha256: str | None
    checks: tuple[BenchmarkPreflightCheck, ...]
    reason: str | None
    ready: bool = False
    stable: bool | None = None


type InputFactory = Callable[
    [BenchmarkBaselineIdentity],
    ContextualBaselineInputPreparationPort | PreflightInputUnavailable,
]


class BenchmarkPreflight:
    """Rebuild every input without constructing runners or touching trace storage."""

    def __init__(
        self, inputs: InputFactory, revision: Callable[[], str], clean: Callable[[], bool | None]
    ) -> None:
        self._inputs = inputs
        self._revision = revision
        self._clean = clean

    def execute(
        self,
        loaded: BenchmarkSuiteJsonLoadSuccess | BenchmarkSuiteJsonLoadFailure,
        repetitions: int = 2,
    ) -> BenchmarkPreflightReport:
        if type(repetitions) is not int or not 1 <= repetitions <= 5:
            raise ValueError("preflight repetitions must be between 1 and 5")
        if not isinstance(loaded, BenchmarkSuiteJsonLoadSuccess):
            return BenchmarkPreflightReport(None, (), "suite_load_failed")
        decoded = loaded.decoding_result
        if not isinstance(decoded, BenchmarkSuiteJsonDecodingSuccess):
            return BenchmarkPreflightReport(None, (), "suite_decode_failed")
        digest = hashlib.sha256(loaded.document_bytes).hexdigest()
        checks: list[BenchmarkPreflightCheck] = []
        for repetition in range(1, repetitions + 1):
            try:
                if self._clean() is not True:
                    return BenchmarkPreflightReport(digest, tuple(checks), "repository_not_clean")
                revision = self._revision()
            except Exception:
                return BenchmarkPreflightReport(digest, tuple(checks), "repository_unavailable")
            if not revision or any(t.repository_version != revision for t in decoded.suite.tasks):
                return BenchmarkPreflightReport(
                    digest, tuple(checks), "repository_revision_mismatch"
                )
            for baseline in BenchmarkBaselineIdentity:
                provider: ContextualBaselineInputPreparationPort | PreflightInputUnavailable
                provider = PreflightInputUnavailable("input_unavailable")
                if baseline is not BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
                    try:
                        provider = self._inputs(baseline)
                    except Exception:
                        provider = PreflightInputUnavailable("input_unavailable")
                for task in decoded.suite.tasks:
                    preparation = DeterministicBenchmarkTaskPreparer().prepare(
                        loaded, task.task_id, baseline
                    )
                    assert isinstance(preparation, BenchmarkTaskPreparationSuccess)
                    checks.append(self._check(repetition, preparation, provider))
            # Detect HEAD changes even on the last pass and for baseline A.
            try:
                unchanged = self._revision() == revision and self._clean() is True
            except Exception:
                unchanged = False
            if not unchanged:
                return BenchmarkPreflightReport(digest, tuple(checks), "repository_changed")
        if any(check.reason is not None for check in checks):
            return BenchmarkPreflightReport(digest, tuple(checks), "input_preparation_failed")
        stable = None
        if repetitions > 1:
            fingerprints: dict[tuple[BenchmarkBaselineIdentity, str], set[str | None]] = {}
            for check in checks:
                fingerprints.setdefault((check.baseline, check.task_id), set()).add(
                    check.messages_sha256
                )
            stable = all(len(values) == 1 for values in fingerprints.values())
        return BenchmarkPreflightReport(
            digest,
            tuple(checks),
            "inputs_changed" if stable is False else None,
            ready=stable is not False,
            stable=stable,
        )

    def _check(
        self,
        repetition: int,
        preparation: BenchmarkTaskPreparationSuccess,
        provider: ContextualBaselineInputPreparationPort | PreflightInputUnavailable,
    ) -> BenchmarkPreflightCheck:
        baseline = preparation.baseline_identity
        task_id = preparation.selected_task.task_id
        configuration = QWEN38_27B_NVFP4_USER_PROMPT_ONLY_RUNNER_CONFIGURATION
        result: object
        try:
            if baseline is BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
                result = DeterministicUserPromptOnlyRunSpecificationPreparer().prepare(
                    DeterministicUserPromptOnlyBaselineInputPreparer().prepare(preparation),
                    configuration,
                )
            else:
                if isinstance(provider, PreflightInputUnavailable):
                    return BenchmarkPreflightCheck(repetition, baseline, task_id, provider.reason)
                source = provider.prepare(preparation)
                # Failures can legitimately retain a different upstream evidence shape.
                if (
                    getattr(source, "source_preparation", None) is not preparation
                    and getattr(source, "outcome", None) == "succeeded"
                ):
                    return BenchmarkPreflightCheck(
                        repetition, baseline, task_id, "disconnected_input"
                    )
                result = DeterministicContextualBaselineRunSpecificationPreparer().prepare(
                    source, configuration
                )
            if isinstance(result, ContextJsonBudgetExceededFailure):
                accounting = result.source_accounting
                return BenchmarkPreflightCheck(
                    repetition,
                    baseline,
                    task_id,
                    "context_budget_exceeded",
                    context_estimated_tokens=accounting.estimated_tokens,
                    maximum_context_tokens=accounting.maximum_context_tokens,
                )
            if not isinstance(
                result,
                UserPromptOnlyRunSpecificationSuccess | ContextualBaselineRunSpecificationSuccess,
            ):
                reason = getattr(result, "reason", None)
                return BenchmarkPreflightCheck(
                    repetition,
                    baseline,
                    task_id,
                    reason.value if isinstance(reason, StrEnum) else "input_preparation_failed",
                )
            messages = json.dumps(
                [message.model_dump(mode="json") for message in result.messages],
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            context_accounting = (
                result.source_preparation.source_context_accounting
                if isinstance(result.source_preparation, SmcContextBaselineInputPreparationSuccess)
                else None
            )
            return BenchmarkPreflightCheck(
                repetition,
                baseline,
                task_id,
                None,
                hashlib.sha256(messages).hexdigest(),
                len((result.system_prompt or "").encode("utf-8")),
                context_estimated_tokens=(
                    context_accounting.estimated_tokens if context_accounting is not None else None
                ),
                maximum_context_tokens=(
                    context_accounting.maximum_context_tokens
                    if context_accounting is not None
                    else None
                ),
            )
        except Exception:
            return BenchmarkPreflightCheck(
                repetition, baseline, task_id, "input_preparation_failed"
            )
