from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from smc.application.serialize_benchmark_suite_json import (
    DeterministicBenchmarkSuiteJsonSerializer,
)
from smc.domain.benchmark_suite import CANONICAL_BENCHMARK_SUITE_V1, BenchmarkSuite
from smc.domain.benchmark_suite_json import (
    CANONICAL_BENCHMARK_SUITE_JSON_V1,
    BenchmarkSuiteJsonDocument,
    BenchmarkSuiteJsonSerializerIdentity,
)
from smc.domain.benchmark_task import (
    CANONICAL_BENCHMARK_TASK_V1,
    BenchmarkExpectedEvidence,
    BenchmarkTask,
    BenchmarkTaskCategory,
)


def _task(task_id: str, prompt: str) -> BenchmarkTask:
    return BenchmarkTask(
        format_identity=CANONICAL_BENCHMARK_TASK_V1,
        task_id=task_id,
        category=BenchmarkTaskCategory.CROSS_STACK_FEATURE,
        prompt=prompt,
        repository_version=f"commit-{task_id}",
        expected_evidence=BenchmarkExpectedEvidence(
            required_artifact_paths=(f"src/{task_id}.ts",),
            forbidden_artifact_paths=(f"fixtures/{task_id}.mock.ts",),
            required_knowledge_ids=(f"RULE-{task_id}",),
            required_pattern_ids=(f"pattern-{task_id}",),
        ),
    )


def _suite() -> BenchmarkSuite:
    return BenchmarkSuite(
        format_identity=CANONICAL_BENCHMARK_SUITE_V1,
        suite_id="phase5-core",
        tasks=(
            _task("task-b", "Implement task-b."),
            _task("task-a", 'Implement "café"\\path.\nKeep evidence.'),
        ),
    )


def test_serializer_produces_exact_utf8_lf_json_and_preserves_source_identity() -> None:
    suite = _suite()

    result = DeterministicBenchmarkSuiteJsonSerializer().serialize(suite)

    assert result.source_suite is suite
    assert result.source_suite.tasks[0] is suite.tasks[0]
    assert result.source_suite.tasks[0].expected_evidence is suite.tasks[0].expected_evidence
    assert result.serializer_identity is CANONICAL_BENCHMARK_SUITE_JSON_V1
    assert result.media_type == "application/json"
    assert result.encoding == "utf-8"
    assert result.text == (
        '{"format_identity":{"name":"canonical_benchmark_suite","version":1},'
        '"suite_id":"phase5-core","tasks":[{"format_identity":'
        '{"name":"canonical_benchmark_task","version":1},"task_id":"task-a",'
        '"category":"cross_stack_feature","prompt":"Implement \\"caf\\u00e9\\"'
        '\\\\path.\\nKeep evidence.","repository_version":"commit-task-a",'
        '"expected_evidence":{"required_artifact_paths":["src/task-a.ts"],'
        '"forbidden_artifact_paths":["fixtures/task-a.mock.ts"],'
        '"required_knowledge_ids":["RULE-task-a"],'
        '"required_pattern_ids":["pattern-task-a"]}},{"format_identity":'
        '{"name":"canonical_benchmark_task","version":1},"task_id":"task-b",'
        '"category":"cross_stack_feature","prompt":"Implement task-b.",'
        '"repository_version":"commit-task-b","expected_evidence":'
        '{"required_artifact_paths":["src/task-b.ts"],'
        '"forbidden_artifact_paths":["fixtures/task-b.mock.ts"],'
        '"required_knowledge_ids":["RULE-task-b"],'
        '"required_pattern_ids":["pattern-task-b"]}}]}\n'
    )
    assert result.text.count("\n") == 1
    assert result.text.endswith("\n") and not result.text.endswith("\n\n")
    assert result.text.encode("utf-8").decode("utf-8") == result.text


def test_serializer_is_deterministic_for_equivalent_canonical_suites() -> None:
    first = _suite()
    second = BenchmarkSuite(
        format_identity=CANONICAL_BENCHMARK_SUITE_V1,
        suite_id=first.suite_id,
        tasks=tuple(reversed(first.tasks)),
    )

    serializer = DeterministicBenchmarkSuiteJsonSerializer()

    assert serializer.serialize(first).text == serializer.serialize(second).text


def test_document_identity_encoding_text_and_immutability_are_closed() -> None:
    suite = _suite()
    result = DeterministicBenchmarkSuiteJsonSerializer().serialize(suite)
    values: dict[str, Any] = {
        "source_suite": suite,
        "serializer_identity": result.serializer_identity,
        "media_type": result.media_type,
        "encoding": result.encoding,
        "text": result.text,
    }

    with pytest.raises(ValidationError):
        BenchmarkSuiteJsonDocument.model_validate({**values, "source_suite": suite.tasks[0]})
    with pytest.raises(ValidationError, match="supported serializer identity"):
        BenchmarkSuiteJsonDocument.model_validate(
            {
                **values,
                "serializer_identity": {
                    "name": "canonical_benchmark_suite_json",
                    "version": 2,
                },
            }
        )
    with pytest.raises(ValidationError, match="application/json media type"):
        BenchmarkSuiteJsonDocument.model_validate({**values, "media_type": "text/json"})
    with pytest.raises(ValidationError, match="UTF-8 encoding"):
        BenchmarkSuiteJsonDocument.model_validate({**values, "encoding": "utf-16"})
    with pytest.raises(ValidationError, match="exact version 1 projection"):
        BenchmarkSuiteJsonDocument.model_validate({**values, "text": "{}\n"})
    with pytest.raises(ValidationError):
        BenchmarkSuiteJsonSerializerIdentity.model_validate(
            {"name": "Canonical Benchmark JSON", "version": 1}
        )
    with pytest.raises(ValidationError):
        BenchmarkSuiteJsonDocument.model_validate({**values, "unknown": "rejected"})
    with pytest.raises(ValidationError):
        result.text = "changed"
    with pytest.raises(ValidationError):
        result.serializer_identity.version = 2
