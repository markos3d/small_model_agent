"""Tree-sitter boundaries for named functions, methods and object event pipelines."""

import tree_sitter_java
import tree_sitter_typescript
from tree_sitter import Language, Node, Parser

from smc.domain.planning_region import PlanningRegion


class TreeSitterPlanningRegions:
    def __init__(self) -> None:
        self._parsers = {
            ".java": Parser(Language(tree_sitter_java.language())),
            ".ts": Parser(Language(tree_sitter_typescript.language_typescript())),
            ".tsx": Parser(Language(tree_sitter_typescript.language_tsx())),
        }

    def regions(self, path: str, text: str) -> tuple[PlanningRegion, ...]:
        suffix = "." + path.rsplit(".", 1)[-1].lower()
        parser = self._parsers.get(suffix)
        if parser is None:
            return ()
        source = text.encode("utf-8")
        root = parser.parse(source).root_node
        if root.has_error:
            return ()
        regions: list[PlanningRegion] = []
        stack = [root]
        while stack:
            node = stack.pop()
            name = node.child_by_field_name("name")
            body = node.child_by_field_name("body")
            if node.type == "variable_declarator":
                value = node.child_by_field_name("value")
                declaration = node.parent
                owner = declaration.parent if declaration is not None else None
                if owner is not None and owner.type == "export_statement":
                    owner = owner.parent
                top_level = owner is not None and owner.type == "program"
                java_field = declaration is not None and declaration.type in {
                    "field_declaration",
                    "constant_declaration",
                }
                if value is not None and (
                    java_field or (top_level and value.type not in {"object", "array"})
                ):
                    body = value.child_by_field_name("body") or value
            if node.type == "pair":
                name = node.child_by_field_name("key")
                value = node.child_by_field_name("value")
                if value is not None and value.type == "call_expression":
                    function = value.child_by_field_name("function")
                    prop = function.child_by_field_name("property") if function else None
                    if prop is not None and _text(prop, source) == "pipe":
                        body = value
            if (
                name is not None
                and body is not None
                and node.type
                in {
                    "method_definition",
                    "method_declaration",
                    "function_declaration",
                    "pair",
                    "variable_declarator",
                }
            ):
                regions.append(
                    PlanningRegion(
                        _text(name, source),
                        node.start_point.row + 1,
                        body.start_point.row + 1,
                        node.end_point.row + (1 if node.end_point.column else 0),
                    )
                )
            stack.extend(reversed(node.named_children))
        return tuple(regions)


def _text(node: Node, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8")
