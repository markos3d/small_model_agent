from smc.domain.knowledge import (
    KnowledgeItem,
    KnowledgePrecedence,
    knowledge_precedence,
    order_knowledge_by_precedence,
)


def knowledge_item(
    identifier: str,
    *,
    origin: str,
    priority: str,
    kind: str = "rule",
    source: str | None = None,
) -> KnowledgeItem:
    return KnowledgeItem.model_validate(
        {
            "id": identifier,
            "kind": kind,
            "priority": priority,
            "status": "active",
            "origin": origin,
            "scope": {"stack": ["angular"]},
            "content": "Use the approved architecture.\n",
            "source": source or f"knowledge/{origin}/{identifier}.md",
        }
    )


def test_precedence_uses_the_first_matching_documented_level() -> None:
    items = (
        knowledge_item(
            "company-architecture",
            origin="company",
            priority="mandatory",
            kind="architecture_decision",
        ),
        knowledge_item(
            "project-architecture",
            origin="project",
            priority="mandatory",
            kind="architecture_decision",
        ),
        knowledge_item(
            "stack-architecture",
            origin="stack",
            priority="mandatory",
            kind="architecture_decision",
        ),
        knowledge_item(
            "project-guideline",
            origin="project",
            priority="recommended",
            kind="guideline",
        ),
        knowledge_item(
            "stack-guideline",
            origin="stack",
            priority="recommended",
            kind="guideline",
        ),
        knowledge_item(
            "company-guideline",
            origin="company",
            priority="recommended",
            kind="guideline",
        ),
        knowledge_item(
            "company-information",
            origin="company",
            priority="informational",
            kind="documentation",
        ),
    )

    assert [knowledge_precedence(item) for item in items] == [
        KnowledgePrecedence.COMPANY_MANDATORY,
        KnowledgePrecedence.PROJECT_MANDATORY,
        KnowledgePrecedence.ARCHITECTURE_DECISION,
        KnowledgePrecedence.PROJECT_RECOMMENDED,
        KnowledgePrecedence.STACK_RECOMMENDED,
        KnowledgePrecedence.GUIDELINE,
        KnowledgePrecedence.UNSPECIFIED,
    ]


def test_precedence_order_is_deterministic_and_does_not_mutate_items() -> None:
    unspecified = knowledge_item(
        "z-unspecified",
        origin="stack",
        priority="informational",
    )
    tied_later = knowledge_item(
        "same",
        origin="project",
        priority="recommended",
        source="knowledge/project/z.md",
    )
    company = knowledge_item(
        "company",
        origin="company",
        priority="mandatory",
    )
    tied_earlier = knowledge_item(
        "same",
        origin="project",
        priority="recommended",
        source="knowledge/project/a.md",
    )
    items = (unspecified, tied_later, company, tied_earlier)
    snapshots = tuple(item.model_dump() for item in items)

    first = order_knowledge_by_precedence(items)
    second = order_knowledge_by_precedence(reversed(items))

    assert [(knowledge_precedence(item), item.id, item.source) for item in first] == [
        (
            KnowledgePrecedence.COMPANY_MANDATORY,
            "company",
            "knowledge/company/company.md",
        ),
        (
            KnowledgePrecedence.PROJECT_RECOMMENDED,
            "same",
            "knowledge/project/a.md",
        ),
        (
            KnowledgePrecedence.PROJECT_RECOMMENDED,
            "same",
            "knowledge/project/z.md",
        ),
        (
            KnowledgePrecedence.UNSPECIFIED,
            "z-unspecified",
            "knowledge/stack/z-unspecified.md",
        ),
    ]
    assert second == first
    assert tuple(item.model_dump() for item in items) == snapshots
