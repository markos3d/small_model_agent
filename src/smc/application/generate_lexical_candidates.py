"""Deterministic lexical candidate generation over already indexed artifacts."""

from __future__ import annotations

import re
from dataclasses import dataclass

from smc.domain.artifact import RepositoryArtifact
from smc.domain.retrieval_candidate import (
    CandidateGenerationOutcome,
    LexicalCandidateGenerationResult,
    LexicalCandidateReason,
    LexicalCandidateReasonCode,
    LexicalEvidenceField,
    LexicalEvidenceMatch,
    LexicalRetrievalCandidate,
    RepositoryArtifactProvenance,
    RetrievalCandidateIdentity,
    RetrievalCandidateSource,
    lexical_candidate_sort_key,
    lexical_reason_sort_key,
)
from smc.domain.task_classification import (
    TaskArtifactTarget,
    TaskClassification,
    TaskStack,
)

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_TASK_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "for",
        "from",
        "in",
        "of",
        "on",
        "the",
        "to",
        "with",
    }
)
_STACK_QUERY_TERMS = {
    TaskStack.ANGULAR: ("angular", "typescript"),
    TaskStack.SPRING: ("java", "spring"),
    TaskStack.POSTGRESQL: ("postgresql", "sql"),
    TaskStack.MIXED: ("angular", "java", "postgresql", "spring", "sql", "typescript"),
    TaskStack.UNKNOWN: (),
}


@dataclass(frozen=True)
class GenerateLexicalCandidatesRequest:
    text: str
    classification: TaskClassification
    artifacts: tuple[RepositoryArtifact, ...]

    def __post_init__(self) -> None:
        if not self.text.strip() or self.text.strip() != self.text:
            raise ValueError("task text must be non-empty and have no surrounding whitespace")
        identities = tuple(artifact.id for artifact in self.artifacts)
        if len(set(identities)) != len(identities):
            raise ValueError("indexed artifacts must have unique identities")


class DeterministicLexicalCandidateGenerator:
    """Generate explainable matches without filtering, scoring, ranking, or selection."""

    def generate(
        self, request: GenerateLexicalCandidatesRequest
    ) -> LexicalCandidateGenerationResult:
        query_terms = tuple(sorted(set(_tokens(request.text)).difference(_TASK_STOP_WORDS)))
        if not request.artifacts:
            return LexicalCandidateGenerationResult(
                outcome=CandidateGenerationOutcome.EMPTY_INDEX,
                query_terms=query_terms,
            )

        candidates = tuple(
            sorted(
                (
                    candidate
                    for artifact in request.artifacts
                    if (
                        candidate := _candidate_for(
                            artifact,
                            query_terms=query_terms,
                            classification=request.classification,
                        )
                    )
                    is not None
                ),
                key=lexical_candidate_sort_key,
            )
        )
        outcome = (
            CandidateGenerationOutcome.MATCHES
            if candidates
            else CandidateGenerationOutcome.NO_MATCH
        )
        return LexicalCandidateGenerationResult(
            outcome=outcome,
            query_terms=query_terms,
            candidates=candidates,
        )


def _candidate_for(
    artifact: RepositoryArtifact,
    *,
    query_terms: tuple[str, ...],
    classification: TaskClassification,
) -> LexicalRetrievalCandidate | None:
    field_terms = _artifact_field_terms(artifact)
    reasons: list[LexicalCandidateReason] = []

    task_matches = _match_terms(query_terms, field_terms)
    if task_matches:
        reasons.append(
            _reason(
                LexicalCandidateReasonCode.TASK_TEXT_TOKEN_MATCH,
                task_matches,
                "normalized task tokens matched indexed artifact metadata",
            )
        )

    if classification.feature_module is not None:
        module_matches = _match_terms(_tokens(classification.feature_module), field_terms)
        if module_matches:
            reasons.append(
                _reason(
                    LexicalCandidateReasonCode.FEATURE_MODULE_TOKEN_MATCH,
                    module_matches,
                    "classified feature-module tokens matched indexed artifact metadata",
                )
            )

    if classification.artifact_target is not TaskArtifactTarget.UNKNOWN:
        target_matches = _match_terms(
            _tokens(classification.artifact_target.value),
            field_terms,
        )
        if target_matches:
            reasons.append(
                _reason(
                    LexicalCandidateReasonCode.ARTIFACT_TARGET_TOKEN_MATCH,
                    target_matches,
                    "classified artifact-target tokens matched indexed artifact metadata",
                )
            )

    stack_matches = _match_terms(_STACK_QUERY_TERMS[classification.stack], field_terms)
    if stack_matches:
        reasons.append(
            _reason(
                LexicalCandidateReasonCode.STACK_TOKEN_MATCH,
                stack_matches,
                "classified stack tokens matched indexed artifact metadata",
            )
        )

    if not reasons:
        return None
    ordered_reasons = tuple(sorted(reasons, key=lexical_reason_sort_key))
    return LexicalRetrievalCandidate(
        identity=RetrievalCandidateIdentity(
            source=RetrievalCandidateSource.REPOSITORY_ARTIFACT,
            value=artifact.id,
        ),
        provenance=RepositoryArtifactProvenance(
            path=artifact.path,
            artifact_type=artifact.artifact_type,
            language=artifact.language,
            symbols=artifact.symbols,
        ),
        reasons=ordered_reasons,
    )


def _artifact_field_terms(
    artifact: RepositoryArtifact,
) -> dict[LexicalEvidenceField, frozenset[str]]:
    symbol_tokens = {token for symbol in artifact.symbols for token in _tokens(symbol)}
    return {
        LexicalEvidenceField.PATH: frozenset(_tokens(artifact.path)),
        LexicalEvidenceField.ARTIFACT_TYPE: frozenset(_tokens(artifact.artifact_type)),
        LexicalEvidenceField.LANGUAGE: frozenset(_tokens(artifact.language or "")),
        LexicalEvidenceField.SYMBOL: frozenset(symbol_tokens),
    }


def _match_terms(
    query_terms: tuple[str, ...],
    field_terms: dict[LexicalEvidenceField, frozenset[str]],
) -> dict[str, tuple[LexicalEvidenceField, ...]]:
    matches: dict[str, tuple[LexicalEvidenceField, ...]] = {}
    for term in query_terms:
        fields = tuple(field for field in LexicalEvidenceField if term in field_terms[field])
        if fields:
            matches[term] = fields
    return matches


def _reason(
    code: LexicalCandidateReasonCode,
    matches: dict[str, tuple[LexicalEvidenceField, ...]],
    detail: str,
) -> LexicalCandidateReason:
    evidence = tuple(
        LexicalEvidenceMatch(term=term, fields=fields) for term, fields in matches.items()
    )
    return LexicalCandidateReason(
        code=code,
        matches=evidence,
        detail=detail,
    )


def _tokens(value: str) -> tuple[str, ...]:
    separated = _CAMEL_BOUNDARY.sub(" ", value)
    return tuple(_TOKEN_PATTERN.findall(separated.casefold()))
