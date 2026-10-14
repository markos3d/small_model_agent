"""Deterministic bounded excerpt retrieval for read-only planning rounds."""

import hashlib
import math
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, replace

from smc.domain.planning_region import PlanningRegion


@dataclass(frozen=True)
class PlanningEvidence:
    path: str
    score: int
    matched_terms: tuple[str, ...]
    excerpts: tuple[str, ...]
    path_matched_terms: tuple[str, ...] = ()
    path_score: int = 0
    regions: tuple[PlanningRegion, ...] = ()

    def lines(self) -> dict[int, str]:
        return {
            int(number): text
            for excerpt in self.excerpts
            for line in excerpt.splitlines()
            for number, _, text in (line.partition(": "),)
        }


def split_identifier(value: str) -> str:
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", value).replace("_", " ")


def identifier_weight(term: str) -> int:
    return 20 if "_" in term or "-" in term else 1


def retrieve_planning_evidence(
    contents: Mapping[str, str], terms: tuple[str, ...]
) -> list[PlanningEvidence]:
    patterns = _term_patterns(terms)
    evidence: list[PlanningEvidence] = []
    body_points: dict[str, dict[str, int]] = {}
    nonempty_paths = {path for path, content in contents.items() if content.strip()}
    document_count = len(nonempty_paths)
    for path, content in sorted(contents.items()):
        lines = content.splitlines()
        if path not in nonempty_paths:
            continue
        normalized_path = (path + " " + split_identifier(path)).lower()
        path_matches = tuple(
            sorted(term for term in terms if patterns[term].search(normalized_path))
        )
        hits: list[tuple[int, tuple[str, ...]]] = []
        for index, line in enumerate(lines):
            normalized_line = (line + " " + split_identifier(line)).lower()
            found = tuple(term for term in terms if patterns[term].search(normalized_line))
            if found:
                hits.append((index, found))
        if not hits and not path_matches:
            continue
        matched = tuple(sorted({term for _, found in hits for term in found} | set(path_matches)))
        body_points[path] = {
            term: identifier_weight(term) * min(5, sum(term in found for _, found in hits))
            for term in matched
        }
        ranges = [
            (max(0, index - 35), min(len(lines), index + 55))
            for index, _ in sorted(
                hits, key=lambda item: (-sum(identifier_weight(term) for term in item[1]), item[0])
            )[:8]
        ]
        if not ranges:
            ranges = [(0, min(len(lines), 90))]
        merged: list[tuple[int, int]] = []
        for start, end in sorted(ranges):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        excerpts = tuple(
            "\n".join(f"{i + 1}: {lines[i]}" for i in range(start, end)) for start, end in merged
        )
        evidence.append(PlanningEvidence(path, 0, matched, excerpts, path_matches))
    frequencies = Counter(term for item in evidence for term in item.matched_terms)
    weights = {
        term: max(1, round(1000 * math.log((document_count + 1) / (frequency + 0.5))))
        for term, frequency in frequencies.items()
    }
    for index, item in enumerate(evidence):
        # Naming a file/module is direct evidence even when its body uses other words.
        # Count each path term once and discount terms common across eligible sources.
        path_score = sum(
            3 * identifier_weight(term) * weights[term] for term in item.path_matched_terms
        )
        score = sum(points * weights[term] for term, points in body_points[item.path].items())
        evidence[index] = replace(item, score=score + path_score, path_score=path_score)
    return sorted(evidence, key=lambda item: (-item.score, item.path))


def _term_patterns(terms: tuple[str, ...]) -> dict[str, re.Pattern[str]]:
    return {
        term: re.compile(
            r"(?<![a-z0-9_])(?:"
            + "|".join(re.escape(value) for value in sorted({term, split_identifier(term).lower()}))
            + r")(?![a-z0-9_])"
        )
        for term in terms
    }


def compact_planning_evidence(item: PlanningEvidence, maximum_lines: int) -> PlanningEvidence:
    """Keep strong hit lines and nearby verified lines without inventing source text."""
    if type(maximum_lines) is not int or maximum_lines <= 0:
        raise ValueError("maximum excerpt lines must be a positive integer")
    lines = item.lines()
    if len(lines) <= maximum_lines:
        return item
    patterns = _term_patterns(item.matched_terms)
    structural = _region_lines(item, lines, patterns, maximum_lines)
    if structural:
        excerpt = "\n".join(f"{number}: {lines[number]}" for number in sorted(structural))
        return replace(item, excerpts=(excerpt,))
    hits = []
    for number, line in lines.items():
        normalized = (line + " " + split_identifier(line)).lower()
        weight = sum(
            identifier_weight(term)
            for term, pattern in patterns.items()
            if pattern.search(normalized)
        )
        if weight:
            hits.append((number, weight))
    anchors = [
        number
        for number, _ in sorted(hits, key=lambda hit: (-hit[1], hit[0]))[: min(8, maximum_lines)]
    ]
    if anchors:
        chosen = sorted(
            lines, key=lambda number: (min(abs(number - anchor) for anchor in anchors), number)
        )[:maximum_lines]
    else:
        chosen = sorted(lines)[:maximum_lines]
    excerpt = "\n".join(f"{number}: {lines[number]}" for number in sorted(chosen))
    return replace(item, excerpts=(excerpt,))


def _region_lines(
    item: PlanningEvidence,
    lines: dict[int, str],
    patterns: dict[str, re.Pattern[str]],
    maximum_lines: int,
) -> set[int]:
    candidates: list[tuple[int, int, PlanningRegion, list[int]]] = []
    for region in item.regions:
        numbers = sorted(
            number for number in lines if region.start_line <= number <= region.end_line
        )
        if not numbers:
            continue
        name_score = sum(
            identifier_weight(term)
            for term, pattern in patterns.items()
            if pattern.search(region.name.lower())
        )
        content = "\n".join(lines[number] for number in numbers)
        normalized = (content + " " + split_identifier(content)).lower()
        score = sum(
            identifier_weight(term)
            for term, pattern in patterns.items()
            if pattern.search(normalized)
        )
        if score or name_score:
            candidates.append((name_score, score, region, numbers))
    if not candidates:
        return set()
    candidates.sort(key=lambda item: (-item[0], -item[1], item[2].start_line))
    chosen: set[int] = set()
    for _, _, region, numbers in candidates:
        remaining = maximum_lines - len(chosen)
        fresh = set(numbers) - chosen
        if len(fresh) <= remaining:
            chosen.update(fresh)
        elif not chosen:
            body = [number for number in numbers if number >= region.body_start_line]
            chosen.update(body[:remaining])
        if len(chosen) == maximum_lines:
            break
    return chosen


def expand_planning_evidence(
    original: list[PlanningEvidence],
    additional: list[PlanningEvidence],
    *,
    cited_paths: tuple[str, ...] = (),
) -> list[PlanningEvidence]:
    """Preserve validated cited context while leaving priority for new evidence."""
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
                tuple(sorted(set(item.path_matched_terms) | set(previous.path_matched_terms))),
                item.path_score if item.score > previous.score else previous.path_score,
                item.regions or previous.regions,
            )
    anchors = [item.path for item in original[:2]]
    cited = set(cited_paths)
    retained = [item.path for item in original[2:] if item.path in cited]
    remaining = [item.path for item in original[2:] if item.path not in cited]
    initial_paths = {item.path for item in original}
    # Repeated paths already merge above; they must not consume the new-evidence slots.
    new_paths = [item.path for item in additional if item.path not in initial_paths]
    # At least the highest-ranked genuinely new file precedes retained citations.
    # Uncited initial hits keep their old position after the new search results.
    ordered = dict.fromkeys([*anchors, *new_paths[:1], *retained, *new_paths[1:], *remaining])
    return [by_path[path] for path in ordered]


def focus_planning_evidence(
    items: list[PlanningEvidence],
    contents: Mapping[str, str],
    terms: tuple[str, ...],
    regions: Mapping[str, tuple[PlanningRegion, ...]],
) -> list[PlanningEvidence]:
    """Prioritize exact declarations and their complete bounded bodies over call sites."""
    requested = {term.casefold() for term in terms}
    focused: list[PlanningEvidence] = []
    remaining: list[PlanningEvidence] = []
    for item in items:
        matches = [
            region for region in regions.get(item.path, ()) if region.name.casefold() in requested
        ]
        if not matches:
            remaining.append(item)
            continue
        lines = contents[item.path].splitlines()
        # Expand only named references within the same verified file, at most two hops.
        # These are retrieval hints, not a claim that every reference is a runtime call.
        frontier = matches
        names = {region.name.casefold() for region in matches}
        for _ in range(2):
            referenced = {
                token.casefold()
                for region in frontier
                for token in re.findall(
                    r"[A-Za-z_][A-Za-z_0-9$]*",
                    "\n".join(lines[region.start_line - 1 : region.end_line]),
                )
            }
            frontier = [
                region
                for region in regions.get(item.path, ())
                if region.name.casefold() in referenced and region.name.casefold() not in names
            ]
            names.update(region.name.casefold() for region in frontier)
            matches.extend(frontier)
        chosen: set[int] = set()
        for region in matches:
            numbers = set(range(region.start_line, region.end_line + 1))
            if len(chosen | numbers) <= 400:
                chosen.update(numbers)
        if not chosen:
            remaining.append(item)
            continue
        excerpt = "\n".join(f"{number}: {lines[number - 1]}" for number in sorted(chosen))
        focused.append(replace(item, excerpts=(excerpt,), regions=tuple(matches)))
    return focused + remaining


def evidence_projection(items: list[PlanningEvidence]) -> list[dict[str, object]]:
    return [
        {
            "source_id": f"S{index + 1}",
            "path": item.path,
            "score": item.score,
            "matched_terms": item.matched_terms,
            "path_matched_terms": item.path_matched_terms,
            "path_score": item.path_score,
            "excerpt_sha256": hashlib.sha256("\n".join(item.excerpts).encode("utf-8")).hexdigest(),
        }
        for index, item in enumerate(items)
    ]
