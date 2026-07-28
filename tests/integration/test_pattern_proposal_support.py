from pathlib import Path

import pytest
from ruamel.yaml import YAML

from smc.adapters.patterns.proposal_support import FilesystemPatternProposalSupport
from smc.domain.pattern import Pattern


def test_support_renders_exact_metadata_and_never_writes(tmp_path: Path) -> None:
    pattern = Pattern.model_validate(
        {
            "id": "angular-customer-v1",
            "name": "Angular customer",
            "status": "candidate",
            "quality": "production",
            "intents": ["create_customer"],
            "stack": {"angular": ">=17"},
            "source": {"repository": "portal", "commit": "abc123"},
            "allowed_copy": ["structure"],
            "prohibited_copy": ["business_constants", "identifiers", "mock_data"],
            "constraints": ["use_facade"],
            "metadata_path": "patterns/angular/angular-customer-v1/pattern.yaml",
            "source_paths": ["patterns/angular/angular-customer-v1/component.ts"],
        }
    )
    support = FilesystemPatternProposalSupport(tmp_path)
    before = tuple(tmp_path.rglob("*"))

    rendered = support.render_metadata(pattern)

    assert YAML(typ="safe").load(rendered) == {
        "id": "angular-customer-v1",
        "name": "Angular customer",
        "status": "candidate",
        "quality": "production",
        "intents": ["create_customer"],
        "stack": {"angular": ">=17"},
        "source": {"repository": "portal", "commit": "abc123"},
        "allowed_copy": ["structure"],
        "prohibited_copy": ["business_constants", "identifiers", "mock_data"],
        "constraints": ["use_facade"],
    }
    assert tuple(tmp_path.rglob("*")) == before


def test_support_reports_existing_destination_and_rejects_escape(tmp_path: Path) -> None:
    destination = tmp_path / "patterns/angular/existing"
    destination.mkdir(parents=True)
    support = FilesystemPatternProposalSupport(tmp_path)

    assert support.destination_exists("patterns/angular/existing")
    assert not support.destination_exists("patterns/angular/new")
    with pytest.raises(ValueError, match="inside the project root"):
        support.destination_exists("../outside")
