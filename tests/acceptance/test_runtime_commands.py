from datetime import UTC, datetime, timedelta

from typer.testing import CliRunner

import smc.cli.main as main
import smc.cli.runtime as runtime
from smc.application.repository_tools import ToolQuery
from smc.application.runtime_sessions import MemorySessionStore, RuntimeSession
from smc.application.tool_governor import ToolDefinition, ToolGovernor
from smc.domain.tool_policy import READ_PHASES


def test_session_list_review_and_cleanup_preserve_other_tasks(monkeypatch):
    store = MemorySessionStore()
    now = datetime.now(UTC)
    store.create(
        RuntimeSession(
            id="a" * 32,
            task="Review availability",
            phase="completed",
            created_at=now,
            expires_at=now + timedelta(hours=24),
            artifact={"answer": "čćšđž [bold]literal[/bold]"},
        )
    )
    store.create(
        RuntimeSession(
            id="b" * 32,
            task="Expired task",
            phase="failed",
            created_at=now - timedelta(hours=74),
            expires_at=now - timedelta(hours=2),
            artifact={},
        )
    )
    monkeypatch.setattr(runtime, "build_runtime_sessions", lambda project: store)
    runner = CliRunner()
    result = runner.invoke(main.app, ["sessions", "list", "--format", "json"])
    assert result.exit_code == 0, result.stdout
    assert '"artifact"' not in result.stdout
    result = runner.invoke(main.app, ["review", "a" * 32])
    assert result.exit_code == 0, result.stdout
    assert "čćšđž [bold]literal[/bold]" in result.stdout
    result = runner.invoke(main.app, ["sessions", "clean", "--format", "json"])
    assert result.exit_code == 0, result.stdout
    assert len(store.list()) == 1
    assert store.get("a" * 32) is not None


def test_tool_cli_uses_governor_and_returns_policy_exit_code(monkeypatch):
    def build(project, phase):
        return ToolGovernor(
            (
                ToolDefinition(
                    "search_code",
                    "Search",
                    READ_PHASES,
                    ToolQuery,
                    lambda query: {"matches": [query.query]},
                ),
            ),
            phase=phase,
        )

    monkeypatch.setattr(runtime, "build_runtime_tools", build)
    runner = CliRunner()
    result = runner.invoke(
        main.app,
        ["tools", "call", "search_code", "--arguments", '{"query":"abc"}', "--format", "json"],
    )
    assert result.exit_code == 0, result.stdout
    assert '"tool_calls"' in result.stdout
    result = runner.invoke(
        main.app, ["tools", "call", "apply_patch", "--arguments", "{}", "--format", "json"]
    )
    assert result.exit_code == 6
    assert "tool_not_allowed" in result.stdout
    result = runner.invoke(main.app, ["tools", "list", "--phase", "execute", "--format", "json"])
    assert result.exit_code == 0
    assert '"tools": []' in result.stdout
