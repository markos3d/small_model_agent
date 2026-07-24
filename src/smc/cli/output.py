import json
from enum import StrEnum
from typing import Any

from rich.console import Console


class OutputFormat(StrEnum):
    HUMAN = "human"
    JSON = "json"


class OutputWriter:
    def __init__(self, output_format: OutputFormat) -> None:
        self._format = output_format
        self._console = Console()

    def write(self, payload: dict[str, Any], human_message: str) -> None:
        if self._format is OutputFormat.JSON:
            print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        else:
            self._console.print(human_message)
