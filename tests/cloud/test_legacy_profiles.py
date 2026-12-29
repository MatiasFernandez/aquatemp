"""The device profiles kept for legacy (aqua_temp_old) accounts: each file says
all it means, without inheriting from another. See their README."""

import json
from pathlib import Path

PROFILES = (
    Path(__file__).parents[2] / "custom_components/aqua_temp/cloud/legacy/profiles"
)


def read_all(pattern: str) -> dict[str, list | dict]:
    return {
        path.name: json.loads(path.read_text(encoding="utf-8"))
        for path in PROFILES.glob(pattern)
    }


def test_every_mapping_is_complete():
    mappings = read_all("mapping.*.json")

    deltas = [name for name, mapping in mappings.items() if "inherits" in mapping]

    assert mappings
    assert deltas == []


def test_every_catalog_is_complete():
    catalogs = read_all("entity_description.*.json")

    # A complete catalog is an array; an object is a delta
    deltas = [name for name, catalog in catalogs.items() if isinstance(catalog, dict)]

    assert catalogs
    assert deltas == []
