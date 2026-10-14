"""Model-authored proposals; citation validity does not establish semantic correctness."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints


def _nonblank(value: str) -> str:
    if not value.strip():
        raise ValueError("text must not be blank")
    return value


# Free prose must not export a substring regex: constrained decoders can interpret
# JSON-schema patterns as whole-string grammars and reduce `\S` to one character.
PlanText = Annotated[
    str, StringConstraints(min_length=8, max_length=4000), AfterValidator(_nonblank)
]
QuoteText = Annotated[
    str, StringConstraints(min_length=1, max_length=4000), AfterValidator(_nonblank)
]
SearchIdentifier = Annotated[
    str,
    StringConstraints(
        min_length=2,
        max_length=80,
        pattern=r"^(?:[A-Za-z_][A-Za-z_0-9]{3,}|[A-Z][A-Z0-9]{1,2}|"
        r"(?:--)?[A-Za-z_][A-Za-z_0-9]*(?:-[A-Za-z_0-9]+)+|--[A-Za-z_][A-Za-z_0-9]*)$",
    ),
]


class _PlanModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class PlanCitation(_PlanModel):
    source_id: Annotated[str, StringConstraints(pattern=r"^S[1-9][0-9]*$")]
    line: int = Field(ge=1)
    quote: QuoteText


class PlanFinding(_PlanModel):
    claim: PlanText
    citations: list[PlanCitation] = Field(min_length=1, max_length=4)


class MissingPlanEvidence(_PlanModel):
    description: PlanText
    search_terms: list[SearchIdentifier] = Field(max_length=6)


class ReadOnlyPlanProposal(_PlanModel):
    format_identity: Literal["grounded_plan_v1"]
    findings: list[PlanFinding] = Field(max_length=12)
    hypotheses: list[PlanText] = Field(max_length=8)
    missing_evidence: list[MissingPlanEvidence] = Field(max_length=6)
    recommendation: PlanText
    implementation_steps: list[PlanText] = Field(max_length=12)
    regression_scenarios: list[PlanText] = Field(max_length=12)
