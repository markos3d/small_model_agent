from smc.application.list_knowledge import ListKnowledge
from smc.domain.knowledge import KnowledgeItem


def knowledge_item(
    identifier: str,
    kind: str,
    status: str,
    source: str,
) -> KnowledgeItem:
    return KnowledgeItem.model_validate(
        {
            "id": identifier,
            "kind": kind,
            "priority": "mandatory",
            "status": status,
            "origin": "company",
            "scope": {"stack": ["angular"]},
            "content": "Use the approved architecture.\n",
            "source": source,
        }
    )


class StubKnowledgeSource:
    def __init__(self, items: tuple[KnowledgeItem, ...]) -> None:
        self._items = items

    def load(self) -> tuple[KnowledgeItem, ...]:
        return self._items


def test_list_knowledge_returns_complete_inventory_in_deterministic_order() -> None:
    items = (
        knowledge_item("z-rule", "rule", "deprecated", "knowledge/stack/z.md"),
        knowledge_item("a-guideline", "guideline", "active", "knowledge/project/a.md"),
        knowledge_item("a-guideline", "guideline", "deprecated", "knowledge/stack/a.md"),
    )

    result = ListKnowledge(StubKnowledgeSource(items)).execute()

    assert [(item.id, item.source, item.status.value) for item in result.items] == [
        ("a-guideline", "knowledge/project/a.md", "active"),
        ("a-guideline", "knowledge/stack/a.md", "deprecated"),
        ("z-rule", "knowledge/stack/z.md", "deprecated"),
    ]
    assert result.counts_by_kind == {"guideline": 2, "rule": 1}
    assert result.counts_by_status == {"active": 1, "deprecated": 2}
