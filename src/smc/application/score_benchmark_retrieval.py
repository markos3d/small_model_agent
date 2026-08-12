"""Deterministically score explicit retrieval observations against benchmark ground truth."""

from __future__ import annotations

from smc.domain.benchmark_retrieval import (
    EXACT_BENCHMARK_RETRIEVAL_SCORER_V1,
    BenchmarkRatioEvidence,
    BenchmarkRetrievalObservation,
    BenchmarkRetrievalScore,
)
from smc.domain.benchmark_task import BenchmarkTask


class DeterministicBenchmarkRetrievalScorer:
    """Compare observed identities with task evidence without loading or rendering anything."""

    def score(
        self,
        task: BenchmarkTask,
        observation: BenchmarkRetrievalObservation,
    ) -> BenchmarkRetrievalScore:
        expected = task.expected_evidence
        observed_artifacts = observation.artifact_paths
        required_artifact_matches = _intersection(
            observed_artifacts,
            expected.required_artifact_paths,
        )
        forbidden_artifact_matches = _intersection(
            observed_artifacts,
            expected.forbidden_artifact_paths,
        )
        required_knowledge_matches = _intersection(
            observation.knowledge_ids,
            expected.required_knowledge_ids,
        )
        approved_pattern_matches = _intersection(
            observation.approved_pattern_ids,
            expected.required_pattern_ids,
        )

        return BenchmarkRetrievalScore(
            scorer_identity=EXACT_BENCHMARK_RETRIEVAL_SCORER_V1,
            source_task=task,
            source_observation=observation,
            selected_file_precision=_ratio(required_artifact_matches, observed_artifacts),
            required_artifact_recall=_ratio(
                required_artifact_matches,
                expected.required_artifact_paths,
            ),
            forbidden_artifact_inclusion=_ratio(
                forbidden_artifact_matches,
                observed_artifacts,
            ),
            required_knowledge_inclusion=_ratio(
                required_knowledge_matches,
                expected.required_knowledge_ids,
            ),
            approved_pattern_inclusion=_ratio(
                approved_pattern_matches,
                expected.required_pattern_ids,
            ),
        )


def _intersection(observed: tuple[str, ...], expected: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(sorted(set(observed).intersection(expected)))


def _ratio(
    numerator_identities: tuple[str, ...],
    denominator_identities: tuple[str, ...],
) -> BenchmarkRatioEvidence:
    return BenchmarkRatioEvidence(
        numerator_count=len(numerator_identities),
        denominator_count=len(denominator_identities),
        numerator_identities=numerator_identities,
        denominator_identities=denominator_identities,
    )
