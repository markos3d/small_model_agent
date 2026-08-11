"""Deterministic production of one independently budgeted JSON context."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from smc.application.account_context_json_tokens import (
    AccountContextJsonTokensRequest,
    DeterministicContextJsonTokenAccountant,
)
from smc.application.aggregate_context_sections import ContextSectionsAggregationResult
from smc.application.ports.context_json_token_estimator import ContextJsonTokenEstimatorPort
from smc.application.render_context_json import (
    DeterministicContextJsonRenderer,
    RenderContextJsonRequest,
)
from smc.application.respond_to_context_json_budget import (
    ContextJsonBudgetResponseResult,
    FailClosedContextJsonBudgetResponder,
    RespondToContextJsonBudgetRequest,
)


class ProduceContextJsonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    context_sections_result: ContextSectionsAggregationResult


class DeterministicContextJsonProductionCoordinator:
    """Compose the completed JSON stages without adding policy or recovery."""

    def __init__(self, estimator: ContextJsonTokenEstimatorPort) -> None:
        self._accountant = DeterministicContextJsonTokenAccountant(estimator)

    def produce(
        self,
        request: ProduceContextJsonRequest,
    ) -> ContextJsonBudgetResponseResult:
        rendering = DeterministicContextJsonRenderer().render(
            RenderContextJsonRequest(
                context_sections_result=request.context_sections_result,
            )
        )
        accounting = self._accountant.account(
            AccountContextJsonTokensRequest(rendering_result=rendering)
        )
        return FailClosedContextJsonBudgetResponder().respond(
            RespondToContextJsonBudgetRequest(accounting_result=accounting)
        )
