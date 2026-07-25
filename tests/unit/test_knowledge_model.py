from datetime import date

import pytest
from pydantic import ValidationError

from smc.domain.knowledge import (
    KnowledgeItem,
    KnowledgeKind,
    KnowledgePriority,
    KnowledgeScope,
    KnowledgeStatus,
)


def make_item(**updates: object) -> KnowledgeItem:
    values: dict[str, object] = {
        "id": "rule-angular-facade",
        "kind": KnowledgeKind.RULE,
        "priority": KnowledgePriority.MANDATORY,
        "status": KnowledgeStatus.ACTIVE,
        "origin": "company",
        "scope": {"stack": ["angular"]},
        "tags": ["http", "architecture"],
        "content": "Components must use a facade.\n",
        "source": "knowledge/company/angular.md",
    }
    values.update(updates)
    return KnowledgeItem.model_validate(values)


def test_knowledge_item_normalizes_unordered_scope_and_tags() -> None:
    item = make_item(scope={"stack": ["spring", "angular"], "modules": ["orders", "customer"]})

    assert item.scope.stack == ("angular", "spring")
    assert item.scope.modules == ("customer", "orders")
    assert item.tags == ("architecture", "http")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "invalid identifier"),
        ("kind", "anti_pattern"),
        ("priority", "critical"),
        ("status", "draft"),
        ("source", "../outside.md"),
        ("source", "C:/outside.md"),
    ],
)
def test_knowledge_item_rejects_invalid_contract_values(field: str, value: str) -> None:
    with pytest.raises(ValidationError):
        make_item(**{field: value})


def test_knowledge_item_requires_a_scoped_selection() -> None:
    with pytest.raises(ValidationError, match="scope must select"):
        make_item(scope=KnowledgeScope())


def test_knowledge_item_rejects_unknown_fields_and_invalid_dates() -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        make_item(unexpected=True)

    with pytest.raises(ValidationError, match="valid_until"):
        make_item(valid_from=date(2026, 2, 1), valid_until=date(2026, 1, 1))


@pytest.mark.parametrize(
    "field",
    ["id", "kind", "priority", "status", "origin", "scope", "content", "source"],
)
def test_knowledge_item_requires_documented_fields(field: str) -> None:
    values = make_item().model_dump()
    del values[field]

    with pytest.raises(ValidationError, match="Field required"):
        KnowledgeItem.model_validate(values)


def test_knowledge_scope_rejects_unknown_and_duplicate_values() -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        make_item(scope={"stack": ["angular"], "unknown": ["value"]})

    with pytest.raises(ValidationError, match="duplicates"):
        make_item(scope={"stack": ["angular", "angular"]})
