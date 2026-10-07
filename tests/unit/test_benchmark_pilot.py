import json
import sqlite3
from pathlib import Path

import pytest

from scripts.benchmark_pilot import (
    Baseline,
    ReviewedTransport,
    require_absent_run,
    write_new,
)
from smc.adapters.runners.openai_compatible_user_prompt_only_runner import HttpTransportResponse


@pytest.mark.parametrize(
    "url,body,timeout",
    [
        ("http://other", b"reviewed", 100),
        ("http://model", b"changed", 100),
        ("http://model", b"reviewed", 101),
    ],
)
def test_changed_request_never_reaches_endpoint(tmp_path, url, body, timeout):
    calls = []
    transport = ReviewedTransport(
        [b"reviewed"], "http://model", 100, tmp_path, send=lambda *args: calls.append(args)
    )
    with pytest.raises(ValueError, match="differs"):
        transport(url, body, timeout)
    assert calls == []
    assert list(tmp_path.iterdir()) == []


def test_capture_preserves_bytes_and_refuses_extra_attempt(tmp_path):
    response = HttpTransportResponse(200, b'{"content":"a\\nb"}')
    calls = []

    def send(*args):
        calls.append(args)
        return response

    transport = ReviewedTransport([b"one", b"two"], "http://model", 100, tmp_path, send)
    assert transport("http://model", b"one", 100) is response
    with pytest.raises(ValueError):
        transport("http://model", b"one", 100)
    assert transport("http://model", b"two", 100) is response
    with pytest.raises(ValueError):
        transport("http://model", b"two", 100)
    assert len(calls) == 2
    assert (tmp_path / "00.response.json").read_bytes() == response.body


def test_timeout_is_recorded_once_without_retry_or_exception_message(tmp_path):
    calls = []

    def send(*args):
        calls.append(args)
        raise TimeoutError("private transport detail")

    transport = ReviewedTransport([b"one"], "http://model", 100, tmp_path, send)
    with pytest.raises(TimeoutError):
        transport("http://model", b"one", 100)
    assert len(calls) == 1
    record = (tmp_path / "00.transport.json").read_text()
    assert json.loads(record)["error_type"] == "TimeoutError"
    assert "private" not in record
    assert not (tmp_path / "00.response.json").exists()


def test_changed_freeze_is_rechecked_before_each_network_call(tmp_path):
    calls = []

    def verify():
        raise ValueError("changed freeze")

    transport = ReviewedTransport(
        [b"one"],
        "http://model",
        100,
        tmp_path,
        send=lambda *args: calls.append(args),
        verify=verify,
    )
    with pytest.raises(ValueError, match="changed freeze"):
        transport("http://model", b"one", 100)
    assert calls == []


def test_existing_output_is_never_replaced(tmp_path):
    path = tmp_path / "result.json"
    write_new(path, b"old evidence")
    with pytest.raises(FileExistsError):
        write_new(path, b"new evidence")
    assert path.read_bytes() == b"old evidence"


@pytest.mark.parametrize("baseline", list(Baseline))
def test_duplicate_run_refused_in_each_baseline_namespace(tmp_path, baseline):
    path = tmp_path / "traces.db"
    connection = sqlite3.connect(path)
    connection.execute(f"CREATE TABLE {baseline.value}_trace_sets (run_id TEXT PRIMARY KEY)")
    connection.execute(f"INSERT INTO {baseline.value}_trace_sets VALUES (?)", ("existing",))
    connection.commit()
    connection.close()
    before = path.read_bytes()
    with pytest.raises(ValueError, match="already exists"):
        require_absent_run(path, baseline, "existing")
    require_absent_run(path, baseline, "new")
    assert path.read_bytes() == before


def test_missing_database_is_not_created(tmp_path: Path):
    path = tmp_path / "missing.db"
    with pytest.raises(sqlite3.OperationalError):
        require_absent_run(path, Baseline.USER_PROMPT_ONLY, "new")
    assert not path.exists()
