"""Read stored runs through existing validated storage and report observable metrics."""

from __future__ import annotations

import hashlib
import json
import re

from smc.application.score_benchmark_retrieval import DeterministicBenchmarkRetrievalScorer
from smc.application.store_contextual_trace_set import (
    ContextualTraceSetStorageCoordinator,
    GetContextualTraceSetRequest,
)
from smc.application.store_user_prompt_only_trace_set import (
    GetUserPromptOnlyTraceSetRequest,
    UserPromptOnlyTraceSetStorageCoordinator,
)
from smc.domain.benchmark_metrics_report import (
    BenchmarkMetricsReport,
    BenchmarkMetricsReportFailure,
    BenchmarkTaskMetrics,
    MetricRatio,
    RetrievalMetrics,
    summarize_task_metrics,
)
from smc.domain.benchmark_retrieval import (
    CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
    BenchmarkRetrievalObservation,
)
from smc.domain.benchmark_retrieval_aggregation_set import BenchmarkBaselineIdentity
from smc.domain.benchmark_suite_json import canonical_benchmark_suite_json_text
from smc.domain.benchmark_task import BenchmarkTask
from smc.domain.contextual_baseline_trace_set_json import (
    AgentsMdTraceInputEvidence,
    ManualFilesTraceInputEvidence,
    SmcContextTraceInputEvidence,
)
from smc.domain.contextual_trace_storage import ContextualTraceSetFound, ContextualTraceSetNotFound
from smc.domain.user_prompt_only_runtime_observation import OpenAiCompatibleRuntimeEvidence
from smc.domain.user_prompt_only_trace import USER_PROMPT_ONLY_RUN_ID_PATTERN
from smc.domain.user_prompt_only_trace_storage import (
    UserPromptOnlyTraceSetFound,
    UserPromptOnlyTraceSetNotFound,
)


class BenchmarkMetricsReportProducer:
    def __init__(
        self,
        user_storage: UserPromptOnlyTraceSetStorageCoordinator,
        contextual_storage: ContextualTraceSetStorageCoordinator,
    ) -> None:
        self._user_storage = user_storage
        self._contextual_storage = contextual_storage

    def produce(
        self, baseline: BenchmarkBaselineIdentity, run_id: str
    ) -> BenchmarkMetricsReport | BenchmarkMetricsReportFailure:
        if re.fullmatch(USER_PROMPT_ONLY_RUN_ID_PATTERN, run_id) is None:
            return BenchmarkMetricsReportFailure(reason="invalid_run_id")
        try:
            return self._produce(baseline, run_id)
        except (TypeError, ValueError, KeyError, AttributeError):
            return BenchmarkMetricsReportFailure(reason="invalid_stored_evidence")

    def _produce(
        self, baseline: BenchmarkBaselineIdentity, run_id: str
    ) -> BenchmarkMetricsReport | BenchmarkMetricsReportFailure:
        tasks: list[BenchmarkTaskMetrics] = []
        if baseline is BenchmarkBaselineIdentity.USER_PROMPT_ONLY:
            lookup = self._user_storage.get(GetUserPromptOnlyTraceSetRequest(run_id=run_id))
            if isinstance(lookup, UserPromptOnlyTraceSetNotFound):
                return BenchmarkMetricsReportFailure(reason="not_found")
            if not isinstance(lookup, UserPromptOnlyTraceSetFound):
                return _storage_failure(lookup.reason.value)
            traces = lookup.source_trace_set
            suite = traces.source_observation_set.source_attempt_set.source_suite
            for task, trace in zip(suite.tasks, traces.traces, strict=True):
                observation = trace.source_observation
                tasks.append(
                    BenchmarkTaskMetrics(
                        task_id=task.task_id,
                        invocation_outcome=trace.source_attempt.invocation_result.outcome.value,
                        runtime=observation.runtime_evidence,
                        elapsed_time=observation.elapsed_time_evidence,
                        api_token_counts=observation.token_count_evidence,
                        termination=observation.termination_evidence,
                        additional_context_utf8_bytes=0,
                        context_estimated_tokens=0,
                        retrieval=_score(task, (), (), ()),
                    )
                )
        else:
            contextual = self._contextual_storage.get(
                GetContextualTraceSetRequest(
                    baseline_identity=baseline,
                    run_id=run_id,
                )
            )
            if isinstance(contextual, ContextualTraceSetNotFound):
                return BenchmarkMetricsReportFailure(reason="not_found")
            if not isinstance(contextual, ContextualTraceSetFound):
                return _storage_failure(contextual.reason.value)
            evidence = contextual.source_decoding.evidence
            suite = evidence.source_suite
            for task, contextual_trace in zip(suite.tasks, evidence.task_traces, strict=True):
                source = contextual_trace.input_evidence
                contextual_observation = contextual_trace.runtime_observation
                retrieval = None
                estimated = None
                estimator = None
                if isinstance(source, AgentsMdTraceInputEvidence):
                    content = source.content
                elif isinstance(source, ManualFilesTraceInputEvidence):
                    content = source.system_input
                    retrieval = _score(
                        task, tuple(item.relative_path for item in source.selected_files), (), ()
                    )
                elif isinstance(source, SmcContextTraceInputEvidence):
                    content = source.system_input
                    estimated = source.context_accounting.estimated_tokens
                    estimator = source.context_accounting.estimator_identity
                    value = json.loads(content)
                    retrieval = _score(
                        task,
                        tuple(item["path"] for item in value["repository_evidence"]),
                        tuple(
                            item["id"]
                            for name in ("mandatory_rules", "architecture_constraints")
                            for item in value[name]
                        ),
                        tuple(item["id"] for item in value["approved_patterns"]),
                    )
                else:
                    return BenchmarkMetricsReportFailure(reason="invalid_stored_evidence")
                tasks.append(
                    BenchmarkTaskMetrics(
                        task_id=task.task_id,
                        invocation_outcome=contextual_trace.invocation_result.outcome.value,
                        runtime=OpenAiCompatibleRuntimeEvidence(
                            api_protocol=contextual_observation.runtime_evidence.api_protocol,
                            reported_runtime_identity=(
                                contextual_observation.runtime_evidence.reported_runtime_identity
                            ),
                            version_evidence=(
                                contextual_observation.runtime_evidence.version_evidence
                            ),
                        ),
                        elapsed_time=contextual_observation.elapsed_time_evidence,
                        api_token_counts=contextual_observation.token_count_evidence,
                        termination=contextual_observation.termination_evidence,
                        additional_context_utf8_bytes=len(content.encode("utf-8")),
                        context_estimated_tokens=estimated,
                        context_estimator_identity=estimator,
                        retrieval=retrieval,
                        retrieval_unavailable_reason="unstructured_instruction_input"
                        if retrieval is None
                        else None,
                    )
                )
        canonical_tasks = tuple(tasks)
        return BenchmarkMetricsReport(
            baseline_identity=baseline,
            run_id=run_id,
            suite_id=suite.suite_id,
            suite_sha256=hashlib.sha256(
                canonical_benchmark_suite_json_text(suite).encode("utf-8")
            ).hexdigest(),
            tasks=canonical_tasks,
            summary=summarize_task_metrics(canonical_tasks),
        )


def _storage_failure(reason: str) -> BenchmarkMetricsReportFailure:
    if reason == "storage_unavailable":
        return BenchmarkMetricsReportFailure(reason="storage_unavailable")
    return BenchmarkMetricsReportFailure(reason="invalid_stored_evidence")


def _score(
    task: BenchmarkTask,
    paths: tuple[str, ...],
    knowledge: tuple[str, ...],
    patterns: tuple[str, ...],
) -> RetrievalMetrics:
    observation = BenchmarkRetrievalObservation(
        format_identity=CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1,
        artifact_paths=tuple(sorted(set(paths))),
        knowledge_ids=tuple(sorted(set(knowledge))),
        approved_pattern_ids=tuple(sorted(set(patterns))),
    )
    score = DeterministicBenchmarkRetrievalScorer().score(task, observation)
    return RetrievalMetrics(
        **{
            name: MetricRatio(
                numerator_count=getattr(score, name).numerator_count,
                denominator_count=getattr(score, name).denominator_count,
            )
            for name in RetrievalMetrics.model_fields
        }
    )
