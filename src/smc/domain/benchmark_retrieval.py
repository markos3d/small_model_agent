"""Closed Phase 5 contracts for retrieval observation and exact evidence scoring."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from smc.domain.benchmark_task import (
    BenchmarkTask,
    normalize_benchmark_artifact_paths,
    normalize_benchmark_evidence_ids,
)


class BenchmarkRetrievalObservationFormatIdentity(BaseModel):
    """Stable name and version of one retrieval-observation contract."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1 = BenchmarkRetrievalObservationFormatIdentity(
    name="canonical_benchmark_retrieval_observation",
    version=1,
)


class BenchmarkRetrievalScorerIdentity(BaseModel):
    """Stable name and version of one benchmark retrieval scorer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$", strict=True)
    version: int = Field(gt=0, strict=True)


EXACT_BENCHMARK_RETRIEVAL_SCORER_V1 = BenchmarkRetrievalScorerIdentity(
    name="exact_benchmark_retrieval_scorer",
    version=1,
)


class BenchmarkRetrievalObservation(BaseModel):
    """Explicit identities observed by one retrieval operation, without runtime coupling."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format_identity: BenchmarkRetrievalObservationFormatIdentity
    artifact_paths: tuple[str, ...]
    knowledge_ids: tuple[str, ...]
    approved_pattern_ids: tuple[str, ...]

    @field_validator("artifact_paths")
    @classmethod
    def normalize_artifact_paths(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return normalize_benchmark_artifact_paths(values)

    @field_validator("knowledge_ids", "approved_pattern_ids")
    @classmethod
    def normalize_evidence_ids(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return normalize_benchmark_evidence_ids(values)

    @model_validator(mode="after")
    def validate_format(self) -> BenchmarkRetrievalObservation:
        if self.format_identity != CANONICAL_BENCHMARK_RETRIEVAL_OBSERVATION_V1:
            raise ValueError(
                "benchmark retrieval observation requires the supported format identity"
            )
        return self


class BenchmarkRatioEvidence(BaseModel):
    """Exact numerator and denominator counts with the identities behind each count."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    numerator_count: int = Field(ge=0, strict=True)
    denominator_count: int = Field(ge=0, strict=True)
    numerator_identities: tuple[str, ...]
    denominator_identities: tuple[str, ...]

    @field_validator("numerator_identities", "denominator_identities")
    @classmethod
    def validate_identity_order(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        if values != tuple(sorted(values)):
            raise ValueError("benchmark ratio identities must use deterministic ordering")
        if len(set(values)) != len(values):
            raise ValueError("benchmark ratio identities must not contain duplicates")
        return values

    @model_validator(mode="after")
    def validate_counts(self) -> BenchmarkRatioEvidence:
        if self.numerator_count != len(self.numerator_identities):
            raise ValueError("benchmark ratio numerator count must match its identities")
        if self.denominator_count != len(self.denominator_identities):
            raise ValueError("benchmark ratio denominator count must match its identities")
        if not set(self.numerator_identities).issubset(self.denominator_identities):
            raise ValueError("benchmark ratio numerator identities must be in its denominator")
        return self


class BenchmarkRetrievalScore(BaseModel):
    """Immutable exact retrieval scores for one task and one explicit observation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    scorer_identity: BenchmarkRetrievalScorerIdentity
    source_task: BenchmarkTask
    source_observation: BenchmarkRetrievalObservation
    selected_file_precision: BenchmarkRatioEvidence
    required_artifact_recall: BenchmarkRatioEvidence
    forbidden_artifact_inclusion: BenchmarkRatioEvidence
    required_knowledge_inclusion: BenchmarkRatioEvidence
    approved_pattern_inclusion: BenchmarkRatioEvidence

    @model_validator(mode="after")
    def validate_scorer(self) -> BenchmarkRetrievalScore:
        if self.scorer_identity != EXACT_BENCHMARK_RETRIEVAL_SCORER_V1:
            raise ValueError("benchmark retrieval score requires the supported scorer identity")
        return self
