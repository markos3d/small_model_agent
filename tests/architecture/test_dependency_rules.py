import ast
from pathlib import Path

SOURCE_ROOT = Path(__file__).parents[2] / "src/smc"


def imported_modules(package: Path) -> set[str]:
    imports: set[str] = set()
    for source_file in package.rglob("*.py"):
        tree = ast.parse(source_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.add(node.module)
    return imports


def test_domain_does_not_import_outward_layers() -> None:
    imports = imported_modules(SOURCE_ROOT / "domain")
    forbidden = ("smc.application", "smc.adapters", "smc.cli")
    assert not any(module.startswith(forbidden) for module in imports)


def test_application_does_not_import_adapters_or_cli() -> None:
    imports = imported_modules(SOURCE_ROOT / "application")
    forbidden = ("smc.adapters", "smc.cli")
    assert not any(module.startswith(forbidden) for module in imports)


def test_cli_uses_composition_root_not_adapters() -> None:
    imports = imported_modules(SOURCE_ROOT / "cli")
    assert not any(module.startswith("smc.adapters") for module in imports)
