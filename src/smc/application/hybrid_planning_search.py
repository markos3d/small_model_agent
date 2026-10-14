"""Hybrid retrieval for live planning; canonical benchmark retrieval is unchanged."""

import hashlib
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Protocol

from smc.application.planning_evidence import (
    PlanningEvidence,
    identifier_weight,
    retrieve_planning_evidence,
)
from smc.domain.artifact import ArtifactQuality, ArtifactRole, RepositoryArtifact
from smc.domain.policies import planning_source_eligibility
from smc.domain.relationship import ArtifactRelationship


class EmbeddingProvider(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class RerankerProvider(Protocol):
    def score(self, query: str, documents: Sequence[str]) -> list[float]: ...


class HybridPlanningSearch:
    def __init__(
        self,
        artifacts: tuple[RepositoryArtifact, ...],
        relationships: tuple[ArtifactRelationship, ...] = (),
        *,
        embeddings: EmbeddingProvider | None = None,
        reranker: RerankerProvider | None = None,
    ) -> None:
        self._artifacts, self._relationships = artifacts, relationships
        self._embeddings, self._reranker = embeddings, reranker
        self.trace: dict[str, object] = {}

    def search(
        self,
        contents: Mapping[str, str],
        terms: tuple[str, ...],
        *,
        migration_evidence: bool = False,
    ) -> list[PlanningEvidence]:
        by_path: dict[str, list[RepositoryArtifact]] = {}
        by_id = {item.id: item for item in self._artifacts}
        for artifact in self._artifacts:
            by_path.setdefault(artifact.path, []).append(artifact)
        safe: dict[str, str] = {}
        exclusions: list[dict[str, str]] = []
        digests: set[str] = set()
        for path, text in sorted(contents.items()):
            if path not in by_path or not all(
                planning_source_eligibility(item, migration_evidence=migration_evidence).eligible
                for item in by_path[path]
            ):
                exclusions.append({"path": path, "reason": "hard_filter"})
                continue
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if digest in digests:
                exclusions.append({"path": path, "reason": "duplicate_content"})
                continue
            digests.add(digest)
            safe[path] = text
        lexical = {item.path: item for item in retrieve_planning_evidence(safe, terms)}
        anchors = tuple(lexical)[:2]
        adjacency: dict[str, dict[str, float]] = {}
        for edge in self._relationships:
            left, right = by_id.get(edge.source_id), by_id.get(edge.target_id)
            if (
                left
                and right
                and left.path in safe
                and right.path in safe
                and left.path != right.path
                and edge.confidence > 0
            ):
                # Several symbol/kind edges can describe the same file pair.
                # Preserve the strongest evidence without rewarding duplicates.
                confidence = max(adjacency.get(left.path, {}).get(right.path, 0.0), edge.confidence)
                adjacency.setdefault(left.path, {})[right.path] = confidence
                adjacency.setdefault(right.path, {})[left.path] = confidence
        graph: dict[str, float] = {}
        for anchor in anchors:
            adjacent = adjacency.get(anchor, {})
            for path, confidence in adjacent.items():
                graph[path] = min(1.0, graph.get(path, 0.0) + confidence / len(adjacent))
        neighbors = set(graph)
        # An explicit identifier must not disappear behind broad graph connectivity.
        identifier_anchors = [
            item.path
            for item in sorted(
                lexical.values(), key=lambda item: (-(item.score - item.path_score), item.path)
            )
            if any(identifier_weight(term) > 1 for term in item.matched_terms)
        ][:2]
        migration_anchors = (
            [
                item.path
                for item in lexical.values()
                if any(a.classification.role is ArtifactRole.MIGRATION for a in by_path[item.path])
                and _has_table_definition(safe[item.path])
            ][:2]
            if migration_evidence
            else []
        )
        protected_anchors = list(dict.fromkeys([*identifier_anchors, *migration_anchors]))
        semantic: dict[str, float] = {}
        query = " ".join(terms)
        paths = list(safe)
        if self._embeddings and paths:
            # Bound each input; providers batch requests and may cache exact inputs.
            vectors = self._embeddings.embed(
                [query, *(path + "\n" + safe[path][:8000] for path in paths)]
            )
            if len(vectors) != len(paths) + 1:
                raise ValueError("invalid embedding count")
            semantic = {
                path: max(0.0, _cosine(vectors[0], vector))
                for path, vector in zip(paths, vectors[1:], strict=True)
            }
        candidates = (
            set(lexical) | neighbors | {path for path, score in semantic.items() if score > 0}
        )
        maximum_lexical = max((item.score for item in lexical.values()), default=1)
        evidence: list[PlanningEvidence] = []
        for path in sorted(candidates):
            item = lexical.get(path)
            components = {
                "semantic": semantic.get(path, 0.0),
                "lexical": item.score / maximum_lexical if item else 0.0,
                "graph": graph.get(path, 0.0),
                "quality": 1.0
                if any(a.classification.quality is ArtifactQuality.APPROVED for a in by_path[path])
                else 0.5,
                "intent": float(any(a.artifact_type.lower() in terms for a in by_path[path])),
                "recency": 0.0,
            }
            weights = {
                "semantic": 0.25,
                "lexical": 0.20,
                "graph": 0.20,
                "quality": 0.20,
                "intent": 0.10,
                "recency": 0.05,
            }
            score = round(
                sum(components[key] * weight for key, weight in weights.items()) * 1000000
            )
            if item is None:
                excerpt = "\n".join(
                    f"{i}: {line}" for i, line in enumerate(safe[path].splitlines()[:90], 1)
                )
                item = PlanningEvidence(path, score, (), (excerpt,))
            evidence.append(replace(item, score=score))
        evidence.sort(key=lambda item: (-item.score, item.path))
        evidence.sort(
            key=lambda item: (
                protected_anchors.index(item.path)
                if item.path in protected_anchors
                else len(protected_anchors),
            )
        )
        evidence = evidence[:100]
        rerank_scores: dict[str, float] = {}
        if self._reranker and evidence:
            values = self._reranker.score(query, ["\n".join(item.excerpts) for item in evidence])
            if len(values) != len(evidence) or any(not math.isfinite(value) for value in values):
                raise ValueError("invalid reranker scores")
            rerank_scores = {item.path: value for item, value in zip(evidence, values, strict=True)}
            evidence.sort(key=lambda item: (-rerank_scores[item.path], -item.score, item.path))
            evidence.sort(
                key=lambda item: (
                    protected_anchors.index(item.path)
                    if item.path in protected_anchors
                    else len(protected_anchors),
                )
            )
        self.trace = {
            "identity": "live_hybrid_retrieval_v6",
            "migration_evidence": migration_evidence,
            "search_terms": terms,
            "semantic_enabled": self._embeddings is not None,
            "reranker_enabled": self._reranker is not None,
            "recency": "unavailable",
            "excluded": exclusions,
            "candidates": [
                {
                    "path": item.path,
                    "hybrid_score": item.score,
                    "semantic": semantic.get(item.path),
                    "graph_neighbor": item.path in neighbors,
                    "graph_score": graph.get(item.path, 0.0),
                    "identifier_anchor": item.path in identifier_anchors,
                    "migration_definition_anchor": item.path in migration_anchors,
                    "lexical_score": lexical[item.path].score if item.path in lexical else 0,
                    "path_matched_terms": item.path_matched_terms,
                    "path_score": item.path_score,
                    "reranker_score": rerank_scores.get(item.path),
                    "rank": index,
                }
                for index, item in enumerate(evidence, 1)
            ],
        }
        return evidence


def _has_table_definition(text: str) -> bool:
    """A lexical DDL hint, excluding comments and quoted SQL bodies."""
    visible: list[str] = []
    index = 0
    while index < len(text):
        if text.startswith("--", index):
            end = text.find("\n", index + 2)
            index = len(text) if end < 0 else end
        elif text.startswith("/*", index):
            depth = 1
            index += 2
            while index < len(text) and depth:
                if text.startswith("/*", index):
                    depth += 1
                    index += 2
                elif text.startswith("*/", index):
                    depth -= 1
                    index += 2
                else:
                    index += 1
            visible.append(" ")
        elif text[index] in "\"'":
            quote = text[index]
            index += 1
            while index < len(text):
                if text[index] == quote:
                    index += 1
                    if index < len(text) and text[index] == quote:
                        index += 1
                        continue
                    break
                if text[index] == "\\" and quote == "'":
                    index += 1
                index += 1
            visible.append(" ")
        elif text[index] == "$" and (
            tag := re.match(r"\$(?:[A-Za-z_][A-Za-z_0-9]*)?\$", text[index:])
        ):
            delimiter = tag.group()
            end = text.find(delimiter, index + len(delimiter))
            index = len(text) if end < 0 else end + len(delimiter)
            visible.append(" ")
        else:
            visible.append(text[index])
            index += 1
    return bool(
        re.search(r"\bCREATE\s+(?:(?:TEMP(?:ORARY)?|UNLOGGED)\s+)?TABLE\b", "".join(visible), re.I)
    )


def _cosine(left: list[float], right: list[float]) -> float:
    if (
        not left
        or len(left) != len(right)
        or any(not math.isfinite(value) for value in [*left, *right])
    ):
        raise ValueError("invalid embedding vectors")
    norm = math.sqrt(sum(value * value for value in left) * sum(value * value for value in right))
    if not norm or not math.isfinite(norm):
        raise ValueError("invalid embedding norm")
    return max(-1.0, min(1.0, sum(a * b for a, b in zip(left, right, strict=True)) / norm))
