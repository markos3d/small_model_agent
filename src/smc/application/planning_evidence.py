"""Deterministic bounded excerpt retrieval for read-only planning rounds."""

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class PlanningEvidence:
    path: str
    score: int
    matched_terms: tuple[str, ...]
    excerpts: tuple[str, ...]

    def lines(self) -> dict[int, str]:
        return {
            int(number): text
            for excerpt in self.excerpts
            for line in excerpt.splitlines()
            for number, _, text in (line.partition(": "),)
        }


def split_identifier(value: str) -> str:
    return re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", value)


def retrieve_planning_evidence(
    contents: Mapping[str, str], terms: tuple[str, ...]
) -> list[PlanningEvidence]:
    patterns = {
        term: re.compile(r"(?<![a-z0-9_])" + re.escape(term) + r"(?![a-z0-9_])") for term in terms
    }
    evidence: list[PlanningEvidence] = []
    for path, content in sorted(contents.items()):
        lines = content.splitlines()
        hits = [
            (index, found)
            for index, line in enumerate(lines)
            if (
                found := tuple(
                    term
                    for term in terms
                    if patterns[term].search((line + " " + split_identifier(line)).lower())
                )
            )
        ]
        if not hits:
            continue
        matched = tuple(sorted({term for _, found in hits for term in found}))
        score = sum(
            (20 if "_" in term else 1) * min(5, sum(term in found for _, found in hits))
            for term in matched
        )
        ranges = [
            (max(0, index - 35), min(len(lines), index + 55))
            for index, _ in sorted(
                hits, key=lambda item: (-sum(20 if "_" in term else 1 for term in item[1]), item[0])
            )[:8]
        ]
        merged: list[tuple[int, int]] = []
        for start, end in sorted(ranges):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        excerpts = tuple(
            "\n".join(f"{i + 1}: {lines[i]}" for i in range(start, end)) for start, end in merged
        )
        evidence.append(PlanningEvidence(path, score, matched, excerpts))
    return sorted(evidence, key=lambda item: (-item.score, item.path))


def expand_planning_evidence(
    original: list[PlanningEvidence], additional: list[PlanningEvidence]
) -> list[PlanningEvidence]:
    """Keep two query anchors first, then follow-up evidence, then remaining initial hits."""
    by_path = {item.path: item for item in original}
    for item in additional:
        previous = by_path.get(item.path)
        if previous is None:
            by_path[item.path] = item
        else:
            lines = previous.lines() | item.lines()
            by_path[item.path] = PlanningEvidence(
                item.path,
                max(item.score, previous.score),
                tuple(sorted(set(item.matched_terms) | set(previous.matched_terms))),
                ("\n".join(f"{number}: {text}" for number, text in sorted(lines.items())),),
            )
    ordered = dict.fromkeys(item.path for item in [*original[:2], *additional, *original[2:]])
    return [by_path[path] for path in ordered]


def evidence_projection(items: list[PlanningEvidence]) -> list[dict[str, object]]:
    return [
        {
            "source_id": f"S{index + 1}",
            "path": item.path,
            "score": item.score,
            "matched_terms": item.matched_terms,
            "excerpt_sha256": hashlib.sha256("\n".join(item.excerpts).encode("utf-8")).hexdigest(),
        }
        for index, item in enumerate(items)
    ]
