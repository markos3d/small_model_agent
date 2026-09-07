import io
import json
import sys
from enum import StrEnum
from typing import Any

from rich.console import Console


class OutputFormat(StrEnum):
    HUMAN = "human"
    JSON = "json"


class OutputWriter:
    def __init__(self, output_format: OutputFormat) -> None:
        if isinstance(sys.stdout, io.TextIOWrapper) and not sys.stdout.isatty():
            sys.stdout.reconfigure(encoding="utf-8")
        self._format = output_format
        self._console = Console()

    def write(self, payload: dict[str, Any], human_message: str, *, literal: bool = False) -> None:
        if self._format is OutputFormat.JSON:
            print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        else:
            self._console.print(human_message, markup=not literal, highlight=not literal)
