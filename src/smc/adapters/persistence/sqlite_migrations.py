"""Shared discipline for packaged contiguous SQLite migration lineages."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from importlib.resources import files


def apply_packaged_migrations(
    connection: sqlite3.Connection,
    *,
    package: str,
    schema_version: int,
) -> None:
    """Apply one packaged contiguous migration lineage transactionally.

    The packaged resources must be exactly the numbered ``.sql`` migrations
    for versions 1 through ``schema_version``, each recording its own version
    in the ``schema_version`` bookkeeping table.
    """

    migration_root = files(package)
    migrations = tuple(
        sorted(
            (
                (int(resource.name.split("_", maxsplit=1)[0]), resource)
                for resource in migration_root.iterdir()
                if resource.name.endswith(".sql")
            ),
            key=lambda item: item[0],
        )
    )
    expected_versions = tuple(range(1, schema_version + 1))
    if tuple(version for version, _ in migrations) != expected_versions:
        raise RuntimeError(f"packaged SQLite migrations must be versions {expected_versions}")

    applied = _applied_schema_versions(connection)
    if applied and applied != set(range(1, max(applied) + 1)):
        raise RuntimeError(f"database has non-contiguous schema versions: {sorted(applied)}")
    if applied and max(applied) > schema_version:
        raise RuntimeError(
            f"database schema version {max(applied)} is newer than supported "
            f"version {schema_version}"
        )
    for version, resource in migrations:
        if version in applied:
            continue
        script = resource.read_text(encoding="utf-8")
        try:
            connection.execute("BEGIN IMMEDIATE")
            for statement in _sql_statements(script):
                connection.execute(statement)
            stored = connection.execute(
                "SELECT 1 FROM schema_version WHERE version = ?", (version,)
            ).fetchone()
            if stored is None:
                raise RuntimeError(
                    f"migration {resource.name} did not record schema version {version}"
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def _applied_schema_versions(connection: sqlite3.Connection) -> set[int]:
    exists = connection.execute(
        """
        SELECT 1
        FROM sqlite_master
        WHERE type = 'table' AND name = 'schema_version'
        """
    ).fetchone()
    if exists is None:
        return set()
    return {int(row[0]) for row in connection.execute("SELECT version FROM schema_version")}


def _sql_statements(script: str) -> Iterable[str]:
    statement = ""
    for line in script.splitlines(keepends=True):
        statement += line
        if sqlite3.complete_statement(statement):
            if statement.strip():
                yield statement
            statement = ""
    if statement.strip():
        raise RuntimeError("packaged SQLite migration contains an incomplete statement")
