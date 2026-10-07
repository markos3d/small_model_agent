"""Patch schema transport without decoder string-length constraints that corrupt escapes."""

from copy import deepcopy

from smc.adapters.runners.vllm_planning_model import VllmPlanningModel
from smc.application.plan_repository_task import PlanningAnswer


class VllmPatchModel(VllmPlanningModel):
    def __init__(
        self, base_url: str, model: str, timeout_seconds: float, enable_thinking: bool = False
    ) -> None:
        # Whole-file proposals need output space; reasoning can exhaust it before any JSON.
        super().__init__(base_url, model, timeout_seconds, enable_thinking)

    def structured_answer(
        self,
        messages: list[dict[str, str]],
        maximum_output: int,
        schema_name: str,
        schema: dict[str, object],
    ) -> PlanningAnswer:
        # Exact live differential: length-constrained strings lost JSON newline escapes.
        # Shape remains constrained here; the full original schema is checked locally.
        transport_schema = deepcopy(schema)
        pending: list[object] = [transport_schema]
        while pending:
            value = pending.pop()
            if isinstance(value, dict):
                if value.get("type") == "string":
                    value.pop("minLength", None)
                    value.pop("maxLength", None)
                pending.extend(value.values())
            elif isinstance(value, list):
                pending.extend(value)
        return super().structured_answer(messages, maximum_output, schema_name, transport_schema)
