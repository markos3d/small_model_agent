"""Deterministic in-memory coordination of the completed lexical retrieval flow."""

from __future__ import annotations

from dataclasses import dataclass

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.application.explain_repository_candidate_failure import (
    DeterministicRepositoryCandidateRetrievalFailureExplainer,
    ExplainRepositoryCandidateRetrievalFailureRequest,
)
from smc.application.explain_repository_candidates import (
    DeterministicRepositoryCandidateRetrievalExplainer,
)
from smc.application.filter_repository_candidates import (
    DeterministicRepositoryCandidateFilter,
    FilterRepositoryCandidatesRequest,
)
from smc.application.generate_lexical_candidates import (
    DeterministicLexicalCandidateGenerator,
    GenerateLexicalCandidatesRequest,
)
from smc.application.rank_repository_candidates import (
    DeterministicRepositoryCandidateLexicalRanker,
)
from smc.application.score_repository_candidates import (
    DeterministicRepositoryCandidateLexicalScorer,
)
from smc.application.trace_repository_candidates import (
    DeterministicRepositoryCandidateRetrievalTracer,
    TraceRepositoryCandidatesRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.retrieval_candidate import (
    LexicalCandidateGenerationResult,
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
    RetrievalCandidateSource,
)
from smc.domain.retrieval_explanation import (
    RepositoryCandidateRetrievalExplanation,
    RepositoryCandidateRetrievalFailure,
    RetrievalFailureReasonCode,
)

type RepositoryCandidateRetrievalFlowResult = (
    RepositoryCandidateRetrievalExplanation | RepositoryCandidateRetrievalFailure
)


@dataclass(frozen=True)
class RunRepositoryCandidateRetrievalRequest:
    text: str
    artifacts: tuple[RepositoryArtifact, ...]
    known_feature_modules: tuple[str, ...] = ()


class DeterministicRepositoryCandidateRetrievalCoordinator:
    """Run the completed lexical stages without I/O, selection, or persistence."""

    def __init__(
        self,
        *,
        candidate_generator: DeterministicLexicalCandidateGenerator | None = None,
    ) -> None:
        self._candidate_generator = candidate_generator or DeterministicLexicalCandidateGenerator()
        self._failure_explainer = DeterministicRepositoryCandidateRetrievalFailureExplainer()

    def retrieve(
        self,
        request: RunRepositoryCandidateRetrievalRequest,
    ) -> RepositoryCandidateRetrievalFlowResult:
        if not request.text.strip() or request.text.strip() != request.text:
            return self._failure(RetrievalFailureReasonCode.TASK_TEXT_INVALID)

        duplicate_failure = self._duplicate_identity_failure(request.artifacts)
        if duplicate_failure is not None:
            return duplicate_failure

        classification = RuleFirstTaskClassifier().classify(
            ClassifyTaskRequest(
                text=request.text,
                known_feature_modules=request.known_feature_modules,
            )
        )
        generation = self._candidate_generator.generate(
            GenerateLexicalCandidatesRequest(
                text=request.text,
                classification=classification,
                artifacts=request.artifacts,
            )
        )
        reconciliation_failure = self._candidate_reconciliation_failure(
            generation,
            request.artifacts,
        )
        if reconciliation_failure is not None:
            return reconciliation_failure

        filtering = DeterministicRepositoryCandidateFilter().filter(
            FilterRepositoryCandidatesRequest(
                classification=classification,
                generation=generation,
                artifacts=request.artifacts,
            )
        )
        scoring = DeterministicRepositoryCandidateLexicalScorer().score(filtering)
        ranking = DeterministicRepositoryCandidateLexicalRanker().rank(scoring)
        trace = DeterministicRepositoryCandidateRetrievalTracer().trace(
            TraceRepositoryCandidatesRequest(
                classification=classification,
                candidate_generation=generation,
                hard_filtering=filtering,
                lexical_scoring=scoring,
                lexical_ranking=ranking,
            )
        )
        return DeterministicRepositoryCandidateRetrievalExplainer().explain(trace)

    def _duplicate_identity_failure(
        self,
        artifacts: tuple[RepositoryArtifact, ...],
    ) -> RepositoryCandidateRetrievalFailure | None:
        artifacts_by_id: dict[str, list[RepositoryArtifact]] = {}
        for artifact in artifacts:
            artifacts_by_id.setdefault(artifact.id, []).append(artifact)
        duplicate_identities = tuple(
            sorted(
                identity
                for identity, matching_artifacts in artifacts_by_id.items()
                if len(matching_artifacts) > 1
            )
        )
        if not duplicate_identities:
            return None

        identity = duplicate_identities[0]
        paths = tuple(sorted({artifact.path for artifact in artifacts_by_id[identity]}))
        return self._failure(
            RetrievalFailureReasonCode.INDEXED_ARTIFACT_IDENTITIES_NOT_UNIQUE,
            candidate_identity=_repository_artifact_identity(identity),
            repository_relative_paths=paths,
        )

    def _candidate_reconciliation_failure(
        self,
        generation: LexicalCandidateGenerationResult,
        artifacts: tuple[RepositoryArtifact, ...],
    ) -> RepositoryCandidateRetrievalFailure | None:
        artifacts_by_id = {artifact.id: artifact for artifact in artifacts}
        for candidate in generation.candidates:
            artifact = artifacts_by_id.get(candidate.identity.value)
            if artifact is None:
                return self._failure(
                    RetrievalFailureReasonCode.CANDIDATE_ARTIFACT_MISSING,
                    candidate_identity=candidate.identity,
                    repository_relative_paths=(candidate.provenance.path,),
                )

            expected_provenance = RepositoryArtifactProvenance(
                path=artifact.path,
                artifact_type=artifact.artifact_type,
                language=artifact.language,
                symbols=artifact.symbols,
            )
            if candidate.provenance != expected_provenance:
                return self._failure(
                    RetrievalFailureReasonCode.CANDIDATE_PROVENANCE_MISMATCH,
                    candidate_identity=candidate.identity,
                    repository_relative_paths=tuple(
                        sorted({candidate.provenance.path, artifact.path})
                    ),
                )
        return None

    def _failure(
        self,
        reason: RetrievalFailureReasonCode,
        *,
        candidate_identity: RetrievalCandidateIdentity | None = None,
        repository_relative_paths: tuple[str, ...] = (),
    ) -> RepositoryCandidateRetrievalFailure:
        return self._failure_explainer.explain(
            ExplainRepositoryCandidateRetrievalFailureRequest(
                reason=reason,
                candidate_identity=candidate_identity,
                repository_relative_paths=repository_relative_paths,
            )
        )


def _repository_artifact_identity(value: str) -> RetrievalCandidateIdentity:
    return RetrievalCandidateIdentity(
        source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
        value=value,
    )
