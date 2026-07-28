"""Read-only output construction over a complete repository-candidate trace."""

from __future__ import annotations

from smc.domain.retrieval_explanation import (
    RepositoryCandidateExplanationOutput,
    RepositoryCandidateRetrievalExplanation,
    RetrievalExplanationOutputCode,
    RetrievalExplanationReasonCode,
)
from smc.domain.retrieval_rank import LexicalRankDisposition
from smc.domain.retrieval_trace import RepositoryCandidateRetrievalTrace


class DeterministicRepositoryCandidateRetrievalExplainer:
    """Expose canonical output views without changing a retrieval decision."""

    def explain(
        self,
        trace: RepositoryCandidateRetrievalTrace,
    ) -> RepositoryCandidateRetrievalExplanation:
        ranked_included_candidates = tuple(
            RepositoryCandidateExplanationOutput(
                output=RetrievalExplanationOutputCode.RANKED_INCLUDED_CANDIDATE,
                reason=RetrievalExplanationReasonCode.LEXICAL_RANK_PRESERVED,
                decision=decision,
            )
            for decision in trace.lexical_ranking.decisions
            if decision.disposition is LexicalRankDisposition.RANKED
        )
        excluded_candidates = tuple(
            RepositoryCandidateExplanationOutput(
                output=RetrievalExplanationOutputCode.EXCLUDED_CANDIDATE,
                reason=RetrievalExplanationReasonCode.HARD_FILTER_EXCLUSION_PRESERVED,
                decision=decision,
            )
            for decision in trace.lexical_ranking.decisions
            if decision.disposition is LexicalRankDisposition.UNRANKED
        )
        return RepositoryCandidateRetrievalExplanation(
            trace=trace,
            outcome=trace.outcome,
            stage_explanations=trace.stages,
            ranked_included_candidates=ranked_included_candidates,
            excluded_candidates=excluded_candidates,
        )
