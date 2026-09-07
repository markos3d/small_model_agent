import json
import os
import subprocess
import sys


def test_redirected_output_is_utf8_even_with_windows_legacy_encoding():
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from smc.cli.output import OutputWriter, OutputFormat; "
            "OutputWriter(OutputFormat.JSON).write("
            "{'answer': 'Elektrana: \\u010d\\u0107\\u0161\\u0111\\u017e'}, '')",
        ],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "cp1252"},
        check=False,
    )
    assert result.returncode == 0, result.stderr.decode("ascii", errors="replace")
    assert json.loads(result.stdout.decode("utf-8")) == {"answer": "Elektrana: čćšđž"}
