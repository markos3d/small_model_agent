"""Operator-configured argv only, with bounded output and process-tree timeout cleanup."""

import os
import signal
import subprocess
import sys
import threading
from contextlib import suppress
from io import BufferedReader
from pathlib import Path
from time import monotonic

from smc.adapters.configuration.model import ExecutionConfig


def _stop(process: subprocess.Popen[bytes]) -> None:
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
    else:
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    if process.poll() is None:
        process.kill()
    process.wait(timeout=5)


def _run(
    root: Path, name: str, argv: tuple[str, ...], policy: ExecutionConfig
) -> dict[str, object]:
    output = bytearray()
    overflow = threading.Event()
    started = monotonic()
    with subprocess.Popen(
        argv,
        cwd=root,
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=os.name != "nt",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
    ) as process:
        assert process.stdout is not None
        stream = process.stdout
        assert isinstance(stream, BufferedReader)

        def drain() -> None:
            while chunk := stream.read1(8192):
                remaining = policy.test_output_bytes - len(output)
                output.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    overflow.set()

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()
        reason = "completed"
        while process.poll() is None or reader.is_alive():
            if overflow.wait(0.02):
                reason = "output_limit"
                _stop(process)
                break
            if monotonic() - started >= policy.test_timeout_seconds:
                reason = "timeout"
                _stop(process)
                break
        reader.join(timeout=2)
        if reader.is_alive():
            reason = "output_incomplete"
        code = process.wait(timeout=5)
    if overflow.is_set():
        reason = "output_limit"
    return {
        "name": name,
        "argv": list(argv),
        "exit_code": code,
        "status": "passed" if code == 0 and reason == "completed" else "failed",
        "reason": reason,
        "output": bytes(output).decode("utf-8", errors="replace"),
        "duration_seconds": round(monotonic() - started, 3),
    }


def run_verification(root: Path, policy: ExecutionConfig) -> list[dict[str, object]]:
    results = []
    for name, argv in policy.test_commands.items():
        try:
            result = _run(root, name, argv, policy)
        except (OSError, subprocess.SubprocessError):
            result = {
                "name": name,
                "argv": list(argv),
                "status": "failed",
                "reason": "command_failed",
            }
        results.append(result)
        if result["status"] != "passed":
            break
    return results
