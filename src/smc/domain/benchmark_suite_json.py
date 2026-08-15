"""Exact Phase 5 JSON document contract for one canonical benchmark suite."""

from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict, Field, InstanceOf, model_validator

from smc.domain.benchmark_suite import BenchmarkSuite


class BenchmarkSuiteJsonSerializerIdentity(BaseModel):
    """Stable name and version of one benchmark-suite JSON contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_SUITE_JSON_V1 = BenchmarkSuiteJsonSerializerIdentity(
    name="canonical_benchmark_suite_json",
    version=1,
)


class BenchmarkSuiteJsonDocument(BaseModel):
    """Immutable exact UTF-8/LF JSON text retaining its complete source suite."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_suite: InstanceOf[BenchmarkSuite]
    serializer_identity: BenchmarkSuiteJsonSerializerIdentity
    media_type: str = Field(strict=True)
    encoding: str = Field(strict=True)
    text: str = Field(strict=True)

    @model_validator(mode="after")
    def validate_document(self) -> BenchmarkSuiteJsonDocument:
        if self.serializer_identity != CANONICAL_BENCHMARK_SUITE_JSON_V1:
            raise ValueError("benchmark-suite JSON requires the supported serializer identity")
        if self.media_type != "application/json":
            raise ValueError("benchmark-suite JSON requires the application/json media type")
        if self.encoding != "utf-8":
            raise ValueError("benchmark-suite JSON requires UTF-8 encoding")
        if self.text != canonical_benchmark_suite_json_text(self.source_suite):
            raise ValueError("benchmark-suite JSON text must be the exact version 1 projection")
        return self


def canonical_benchmark_suite_json_text(source: BenchmarkSuite) -> str:
    """Render the exact canonical version 1 UTF-8/LF JSON text projection."""

    return (
        json.dumps(
            _canonical_benchmark_suite_json_projection(source),
            ensure_ascii=True,
            allow_nan=False,
            sort_keys=False,
            separators=(",", ":"),
        )
        + "\n"
    )


def _canonical_benchmark_suite_json_projection(source: BenchmarkSuite) -> dict[str, object]:
    """Build the exact ordered version 1 benchmark-suite JSON value."""

    return {
        "format_identity": {
            "name": source.format_identity.name,
            "version": source.format_identity.version,
        },
        "suite_id": source.suite_id,
        "tasks": [
            {
                "format_identity": {
                    "name": task.format_identity.name,
                    "version": task.format_identity.version,
                },
                "task_id": task.task_id,
                "category": task.category.value,
                "prompt": task.prompt,
                "repository_version": task.repository_version,
                "expected_evidence": {
                    "required_artifact_paths": list(task.expected_evidence.required_artifact_paths),
                    "forbidden_artifact_paths": list(
                        task.expected_evidence.forbidden_artifact_paths
                    ),
                    "required_knowledge_ids": list(task.expected_evidence.required_knowledge_ids),
                    "required_pattern_ids": list(task.expected_evidence.required_pattern_ids),
                },
            }
            for task in source.tasks
        ],
    }
