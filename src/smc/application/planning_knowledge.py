"""Select existing validated knowledge and approved patterns for live planning."""

from datetime import date

from smc.application.classify_task import ClassifyTaskRequest, RuleFirstTaskClassifier
from smc.domain.context_mandatory_rules import knowledge_scope_matches
from smc.domain.context_patterns import ProjectStackVersion, plan_pattern_selection
from smc.domain.knowledge import KnowledgeItem, KnowledgeStatus, order_knowledge_by_precedence
from smc.domain.pattern import Pattern


def planning_knowledge(
    task: str,
    knowledge: tuple[KnowledgeItem, ...],
    patterns: tuple[Pattern, ...],
    *,
    task_intents: tuple[str, ...] = (),
    stack_versions: tuple[ProjectStackVersion, ...] = (),
    as_of: date,
) -> dict[str, object]:
    classification = RuleFirstTaskClassifier().classify(ClassifyTaskRequest(text=task))
    selected = order_knowledge_by_precedence(
        item
        for item in knowledge
        if item.status is KnowledgeStatus.ACTIVE
        and knowledge_scope_matches(item.scope, classification)
        and (item.valid_from is None or item.valid_from <= as_of)
        and (item.valid_until is None or as_of <= item.valid_until)
    )
    decisions = plan_pattern_selection(patterns, task_intents, stack_versions)
    approved = [
        decision.pattern
        for decision in decisions
        if decision.outcome.value == "selected"
        and (decision.pattern.valid_from is None or decision.pattern.valid_from <= as_of)
        and (decision.pattern.valid_until is None or as_of <= decision.pattern.valid_until)
    ]
    return {
        "as_of": as_of.isoformat(),
        "classification": classification.model_dump(mode="json"),
        "knowledge": [item.model_dump(mode="json") for item in selected],
        "approved_patterns": [item.model_dump(mode="json") for item in approved],
        "pattern_absence_recorded": not approved,
        "pattern_decisions": [item.model_dump(mode="json") for item in decisions],
        "conflict_policy": "All applicable mandatory rules retained in precedence order; "
        "unresolved semantic conflicts must be reported as missing evidence, "
        "not silently resolved.",
    }
