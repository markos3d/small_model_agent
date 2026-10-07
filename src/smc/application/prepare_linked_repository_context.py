"""Experimental Phase 4 lexical seeds with bounded graph expansion and unique files.

This is an opt-in representation, not canonical_context_json or the live planner.
Import edges establish source dependencies, not proof of individual method calls.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction
from typing import Protocol

from smc.application.allocate_context_section_budgets import (
    AllocateContextSectionBudgetsRequest,
    DeterministicContextSectionBudgetAllocator,
)
from smc.application.run_repository_candidate_retrieval import (
    DeterministicRepositoryCandidateRetrievalCoordinator,
    RunRepositoryCandidateRetrievalRequest,
)
from smc.domain.artifact import RepositoryArtifact
from smc.domain.context_budget import ContextSectionIdentity
from smc.domain.policies import repository_artifact_hard_filter
from smc.domain.relationship import ArtifactRelationship, RelationshipKind
from smc.domain.retrieval_explanation import RepositoryCandidateRetrievalFailure
from smc.domain.retrieval_filter import CandidateFilterDisposition

FORMAT = "experimental_lexical_linked_context_v1"
_LINKS = {
    RelationshipKind.IMPORTS,
    RelationshipKind.INJECTS,
    RelationshipKind.USES_TEMPLATE,
    RelationshipKind.USES_STYLE,
}


class LinkedContextSource(Protocol):
    def read(self, path: str) -> str: ...


@dataclass(frozen=True)
class LinkedContext:
    text: str
    paths: tuple[str, ...]
    estimated_tokens: int
    evidence_estimated_tokens: int
    evidence_capacity_tokens: int
    exclusions: tuple[tuple[str, str], ...]


def prepare_linked_repository_context(
    task: str,
    artifacts: tuple[RepositoryArtifact, ...],
    relationships: tuple[ArtifactRelationship, ...],
    source: LinkedContextSource,
    count_tokens: Callable[[str], int],
    *,
    maximum_files: int,
    maximum_tokens: int,
    output_reserve: int,
    known_feature_modules: tuple[str, ...] = (),
    supporting_sections: dict[str, object] | None = None,
) -> LinkedContext:
    if type(maximum_files) is not int or maximum_files <= 0:
        raise ValueError("maximum_files must be a positive integer")
    budget = DeterministicContextSectionBudgetAllocator().allocate(
        AllocateContextSectionBudgetsRequest(
            maximum_tokens=maximum_tokens, model_output_reserve_tokens=output_reserve
        )
    )
    capacity = next(
        b.allocated_tokens
        for b in budget.section_budgets
        if b.section is ContextSectionIdentity.REPOSITORY_EVIDENCE
    )
    retrieval = DeterministicRepositoryCandidateRetrievalCoordinator().retrieve(
        RunRepositoryCandidateRetrievalRequest(task, artifacts, known_feature_modules)
    )
    if isinstance(retrieval, RepositoryCandidateRetrievalFailure):
        raise ValueError(retrieval.reason.value)
    by_id = {a.id: a for a in artifacts}
    by_path: dict[str, list[RepositoryArtifact]] = {}
    for artifact in artifacts:
        by_path.setdefault(artifact.path, []).append(artifact)
    # Full-file representation must not disclose an ineligible sibling artifact.
    eligible = {
        p
        for p, group in by_path.items()
        if all(
            repository_artifact_hard_filter(a, retrieval.trace.classification).disposition
            is CandidateFilterDisposition.INCLUDED
            for a in group
        )
    }
    ranks: dict[str, int] = {}
    for candidate in retrieval.ranked_included_candidates:
        path = candidate.decision.score_decision.filter_decision.candidate.provenance.path
        if path in eligible:
            ranks.setdefault(path, len(ranks))
    seeds = tuple(ranks)[:maximum_files]
    adjacency: dict[str, dict[str, ArtifactRelationship]] = {}
    for indexed_edge in sorted(
        relationships, key=lambda r: (r.kind.value, r.source_id, r.target_id)
    ):
        if indexed_edge.source_id not in by_id or indexed_edge.target_id not in by_id:
            raise ValueError("relationship endpoint missing from index")
        a, b = by_id[indexed_edge.source_id].path, by_id[indexed_edge.target_id].path
        if indexed_edge.kind not in _LINKS or a == b or a not in eligible or b not in eligible:
            continue
        adjacency.setdefault(a, {}).setdefault(b, indexed_edge)
        adjacency.setdefault(b, {}).setdefault(a, indexed_edge)
    seed_set = set(seeds)

    def support(path: str) -> Fraction:
        return sum(
            (Fraction(1, ranks[p] + 1) for p in seed_set.intersection(adjacency.get(path, {}))),
            Fraction(),
        )

    # A shared dependency/caller can connect multiple lexical hits. Reciprocal-rank
    # support avoids letting an incidental first hit consume the entire file budget.
    hubs = sorted(
        (p for p in adjacency if support(p) > 0),
        key=lambda p: (-support(p), ranks.get(p, len(ranks)), p),
    )
    roots = tuple(dict.fromkeys((*hubs[:1], *seeds))) if seeds else ()

    items: list[dict[str, object]] = []
    paths: list[str] = []
    exclusions: list[tuple[str, str]] = []
    visited: set[str] = set()
    evidence_tokens = 0

    def render(entries: list[dict[str, object]]) -> str:
        return (
            json.dumps(
                {
                    "format_identity": FORMAT,
                    "task": task,
                    "supporting_sections": supporting_sections or {},
                    "repository_evidence": entries,
                },
                ensure_ascii=True,
                sort_keys=True,
                separators=(",", ":"),
            )
            + "\n"
        )

    def count(text: str) -> int:
        value = count_tokens(text)
        if type(value) is not int or value < 0:
            raise ValueError("invalid token estimate")
        return value

    if count(render(items)) > budget.maximum_context_tokens:
        raise ValueError("context_budget_exceeded")
    for seed in roots:
        queue: list[tuple[str, int, str | None, ArtifactRelationship | None]] = [
            (seed, 0, None, None)
        ]
        while queue and len(paths) < maximum_files:
            companions = {RelationshipKind.USES_TEMPLATE, RelationshipKind.USES_STYLE}
            queue.sort(
                key=lambda entry: (
                    0 if entry[3] and entry[3].kind in companions else 1,
                    0 if entry[0] in seed_set else 1,
                    ranks.get(entry[0], len(ranks)),
                    entry[1],
                    entry[0],
                    entry[2] or "",
                )
            )
            path, depth, parent, edge = queue.pop(0)
            if path in visited:
                continue
            visited.add(path)
            content = source.read(path)
            estimated = (len(content.encode("utf-8")) + 3) // 4
            item: dict[str, object] = {
                "path": path,
                "content": content,
                "references": [
                    {"id": a.id, "symbols": a.symbols, "artifact_type": a.artifact_type}
                    for a in sorted(by_path[path], key=lambda a: a.id)
                ],
                "selection": {
                    "seed": seed,
                    "depth": depth,
                    "parent": parent,
                    "lexical_rank": ranks[path] + 1 if path in ranks else None,
                    "root_support": str(support(seed)),
                    "relationship": edge.model_dump(mode="json") if edge else None,
                },
            }
            if evidence_tokens + estimated > capacity:
                exclusions.append((path, "evidence_budget"))
                continue
            if count(render([*items, item])) > budget.maximum_context_tokens:
                exclusions.append((path, "context_budget"))
                continue
            items.append(item)
            paths.append(path)
            evidence_tokens += estimated
            neighbors = sorted(adjacency.get(path, {}))
            # A component at hop two still needs its directly owned template/style.
            neighbors = [
                p
                for p in neighbors
                if p not in visited
                and (depth < 2 or (depth == 2 and adjacency[path][p].kind in companions))
            ]
            queue.extend((p, depth + 1, path, adjacency[path][p]) for p in neighbors)
    text = render(items)
    return LinkedContext(
        text, tuple(paths), count(text), evidence_tokens, capacity, tuple(exclusions)
    )
