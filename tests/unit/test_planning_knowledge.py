from datetime import date

from smc.application.planning_knowledge import planning_knowledge
from smc.domain.knowledge import KnowledgeItem


def rule(identifier, **overrides):
    values = {
        "id": identifier,
        "kind": "rule",
        "priority": "mandatory",
        "status": "active",
        "origin": "company",
        "scope": {"stack": ["spring"]},
        "content": identifier,
        "source": "knowledge/company/" + identifier + ".md",
    }
    return KnowledgeItem.model_validate(values | overrides)


def test_applicable_mandatory_rules_are_preserved_in_precedence_order_with_explicit_absence():
    items = (
        rule("project", origin="project"),
        rule("company"),
        rule("deprecated", status="deprecated"),
        rule("frontend", scope={"stack": ["angular"]}),
        rule("expired", valid_until=date(2020, 1, 1)),
    )
    result = planning_knowledge("Modify a Spring service", items, (), as_of=date(2026, 1, 1))
    assert [item["id"] for item in result["knowledge"]] == ["company", "project"]
    assert result["pattern_absence_recorded"] is True
    assert result["as_of"] == "2026-01-01"


def test_unknown_task_scope_does_not_silently_drop_mandatory_rules():
    result = planning_knowledge("istrazi ovo", (rule("backend"),), (), as_of=date(2026, 1, 1))
    assert [item["id"] for item in result["knowledge"]] == ["backend"]
