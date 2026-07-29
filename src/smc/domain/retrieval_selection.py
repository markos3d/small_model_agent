from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, model_validator

from smc.domain.retrieval_explanation import (
    RepositoryCandidateExplanationOutput,
    RepositoryCandidateRetrievalExplanation,
)
from smc.domain.retrieval_trace import RetrievalTraceOutcomeCode


class RepositoryCandidateSelection(BaseModel):
    """A bounded output view over one successful retrieval explanation."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source_explanation: RepositoryCandidateRetrievalExplanation
    outcome: RetrievalTraceOutcomeCode
    maximum_included_candidates: int = Field(gt=0, strict=True)
    selected_ranked_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()
    excluded_candidates: tuple[RepositoryCandidateExplanationOutput, ...] = ()

    @model_validator(mode="after")
    def validate_selection(self) -> RepositoryCandidateSelection:
        if self.outcome is not self.source_explanation.outcome:
            raise ValueError("selection outcome must preserve the explanation outcome")

        expected_selected = self.source_explanation.ranked_included_candidates[
            : self.maximum_included_candidates
        ]
        if self.selected_ranked_candidates != expected_selected:
            raise ValueError("selected candidates must preserve the bounded lexical rank prefix")
        if self.excluded_candidates != self.source_explanation.excluded_candidates:
            raise ValueError("selection must preserve every hard-filter exclusion unchanged")
        return self
