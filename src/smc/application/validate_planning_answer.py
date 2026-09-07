"""Check a model proposal against exactly the numbered source lines it received."""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from pydantic import ValidationError

from smc.domain.read_only_plan import ReadOnlyPlanProposal


@dataclass(frozen=True)
class PlanningAnswerValidation:
    status: Literal["valid", "invalid_schema", "invalid_citations"]
    proposal: ReadOnlyPlanProposal | None
    issues: tuple[dict[str, str | int], ...] = ()


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def validate_planning_answer(
    text: str, sources: Mapping[str, Mapping[int, str]]
) -> PlanningAnswerValidation:
    try:
        if len(text) > 200_000:
            raise ValueError("proposal too large")
        value = json.loads(text, object_pairs_hook=_unique_object)
        proposal = ReadOnlyPlanProposal.model_validate(value)
    except (ValueError, ValidationError, RecursionError):
        return PlanningAnswerValidation("invalid_schema", None)
    issues: list[dict[str, str | int]] = []
    for finding_index, finding in enumerate(proposal.findings):
        for citation_index, citation in enumerate(finding.citations):
            lines = sources.get(citation.source_id)
            reason = (
                "unknown_source"
                if lines is None
                else "line_not_supplied"
                if citation.line not in lines
                else "quote_mismatch"
                if citation.quote not in lines[citation.line]
                else None
            )
            if reason:
                issues.append(
                    {"finding": finding_index, "citation": citation_index, "reason": reason}
                )
    return PlanningAnswerValidation(
        "invalid_citations" if issues else "valid", proposal, tuple(issues)
    )


def render_planning_proposal(proposal: ReadOnlyPlanProposal, paths: Mapping[str, str]) -> str:
    notice = (
        "Provisional model proposal — unresolved evidence gaps remain."
        if proposal.missing_evidence
        else "Model proposal — semantic correctness has not been verified."
    )
    lines = [notice, "", proposal.recommendation]
    if proposal.findings:
        lines.extend(["", "Findings — citations checked; conclusions not independently verified:"])
        for finding in proposal.findings:
            citations = "; ".join(
                f"{paths[item.source_id]}:{item.line} — {item.quote}" for item in finding.citations
            )
            lines.append(f"- {finding.claim}\n  {citations}")
    sections = (
        ("Hypotheses", proposal.hypotheses),
        ("Missing evidence", [item.description for item in proposal.missing_evidence]),
        ("Proposed implementation steps", proposal.implementation_steps),
        ("Proposed regression scenarios (not executed)", proposal.regression_scenarios),
    )
    for heading, items in sections:
        if items:
            lines.extend(["", heading + ":", *("- " + item for item in items)])
    return "\n".join(lines)
