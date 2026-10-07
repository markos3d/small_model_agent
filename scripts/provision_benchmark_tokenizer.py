"""Explicitly provision the legacy benchmark tokenizer from one immutable public revision."""

from __future__ import annotations

import argparse
import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path

from smc.adapters.qwen35_context_json_token_estimator import _QWEN35_27B_TOKENIZER_SHA256

TOKENIZER_URL = (
    "https://huggingface.co/Qwen/Qwen3.5-27B/resolve/"
    "fc05daec18b0a78c049392ed2e771dde82bdf654/tokenizer.json"
)
MAXIMUM_BYTES = 32 * 1024 * 1024


def provision(destination: Path) -> str:
    """Download, validate, and publish without replacing any existing filesystem entry."""
    if os.path.lexists(destination):
        raise FileExistsError("destination exists")
    with urllib.request.urlopen(TOKENIZER_URL, timeout=60) as response:
        document = response.read(MAXIMUM_BYTES + 1)
    if len(document) > MAXIMUM_BYTES:
        raise ValueError("artifact exceeds the download bound")
    digest = hashlib.sha256(document).hexdigest()
    if digest != _QWEN35_27B_TOKENIZER_SHA256:
        raise ValueError("artifact digest mismatch")
    # The parent must already exist. Publish only a complete, flushed artifact.
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destination.parent, prefix=".smc-tokenizer-", delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(document)
            output.flush()
            os.fsync(output.fileno())
        # link() creates exclusively on both Windows and Unix, including destination races.
        os.link(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink()
    return digest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", type=Path, help="New tokenizer file in an existing directory."
    )
    args = parser.parse_args()
    try:
        digest = provision(args.destination)
    except FileExistsError:
        parser.exit(2, "Destination exists; choose a new filename.\n")
    except (OSError, ValueError):
        parser.exit(2, "Tokenizer unavailable or invalid; destination was not replaced.\n")
    print(f"Verified benchmark tokenizer SHA-256: {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
