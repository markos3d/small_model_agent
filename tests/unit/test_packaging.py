import tomllib
from pathlib import Path

_REPOSITORY_ROOT = Path(__file__).parents[2]
_LINEAGES = (
    "src/smc/adapters/persistence/migrations",
    "src/smc/adapters/persistence/benchmark_migrations",
)


def test_every_packaged_sql_migration_has_a_wheel_force_include_entry() -> None:
    pyproject = tomllib.loads(
        (_REPOSITORY_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    )
    force_include = pyproject["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]

    for lineage in _LINEAGES:
        migrations = sorted((_REPOSITORY_ROOT / lineage).glob("*.sql"))
        assert migrations, f"no packaged migrations found in {lineage}"
        for migration in migrations:
            source = f"{lineage}/{migration.name}"
            assert force_include.get(source) == source.removeprefix("src/"), (
                f"missing or mismatched wheel force-include entry for {source}"
            )
