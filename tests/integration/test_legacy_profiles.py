"""Legacy (aqua_temp_old) config entries read device profiles of their own and
name their entities from them, whatever the other API types' profiles and the
translations say. What those entries do is compared in test_legacy_behavior.py."""

import json
from pathlib import Path

import pytest

from custom_components.aqua_temp.diagnostics import async_get_config_entry_diagnostics
from custom_components.aqua_temp.managers.aqua_temp_config_manager import (
    AquaTempConfigManager,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify
from tests.cloud.mock_cloud import DATA, DATA_IDLE, DEVICE_CODE, load_fixture
from tests.harness import MockConfigEntry

DEVICE_LIST = "app/device/deviceList"

LEGACY_PROFILES = (
    Path(__file__).parents[2] / "custom_components/aqua_temp/cloud/legacy/profiles"
)

HITEMP = "1245226668902080512"
AQUA_TEMP = "1442284873216843776"
# In the pool heat pump class, with no profile files of its own
PEISA = "1132174963097280512"

LEGACY = pytest.mark.parametrize("api_type", ["aqua_temp_old"])


def legacy_responses(product_id: str) -> dict:
    """An account with one heat pump of that product."""
    device_list = load_fixture("aqua_temp_old", "synthetic/device_list")
    device_list["object_result"][0]["product_id"] = product_id

    return {
        DEVICE_LIST: device_list,
        "app/device/getDataByCode": "synthetic/get_data_by_code",
        "app/device/getDeviceStatus": "synthetic/device_status",
        "device/sendDevicePassthroughInstruction": "synthetic/passthrough_success",
    }


def current_responses(product_id: str) -> dict:
    device_list = load_fixture("aqua_temp", "synthetic/device_list")
    device_list["objectResult"][0]["productId"] = product_id

    return {DEVICE_LIST: device_list, DATA: DATA_IDLE}


def entity_names(hass: HomeAssistant, entry: MockConfigEntry) -> dict[str, tuple]:
    """Each entity's name and translation key, by unique id."""
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)

    return {
        entity.unique_id: (entity.original_name, entity.translation_key)
        for entity in entities
    }


@pytest.mark.parametrize(
    ("api_type", "cloud_responses", "expected"),
    [
        ("aqua_temp_old", legacy_responses(PEISA), ["pool_heat_pump"]),
        ("aqua_temp", current_responses(PEISA), ["default", "pool_heat_pump"]),
    ],
    ids=["legacy", "current"],
)
async def test_only_a_legacy_entry_reads_the_legacy_profiles(hass, entry, expected):
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    # The class's files are complete in the legacy folder, and deltas in the other
    [device] = diagnostics["devices"]
    profile = device["device"]["profile"]
    assert (profile["mapping_chain"], profile["catalog_chain"]) == (expected, expected)


@LEGACY
@pytest.mark.parametrize(
    ("cloud_responses", "catalog"),
    [
        (legacy_responses("1000000000000000000"), "default"),
        (legacy_responses(PEISA), "pool_heat_pump"),
        (legacy_responses(HITEMP), HITEMP),
        (legacy_responses(AQUA_TEMP), AQUA_TEMP),
        (legacy_responses("1732565142225256450"), "1732565142225256450"),
    ],
    ids=["unknown", "pool_heat_pump", "hitemp", "aqua_temp", "1732565142225256450"],
)
async def test_legacy_catalog_entities_are_named_by_the_legacy_catalog(
    hass, entry, catalog
):
    path = LEGACY_PROFILES / f"entity_description.{catalog}.json"

    # No translation key, so a name in the translations can't replace it. Bit
    # codes are left out: a legacy account can't read them
    expected = {
        slugify(f"aqua_temp_{item['platform']}_{item['key']}_{DEVICE_CODE}"): (
            item["name"],
            None,
        )
        for item in json.loads(path.read_text(encoding="utf-8"))
        if item.get("platform") and "request_field" not in item
    }

    names = entity_names(hass, entry)
    assert expected
    assert {unique_id: names.get(unique_id) for unique_id in expected} == expected


@LEGACY
@pytest.mark.parametrize("cloud_responses", [legacy_responses(PEISA)], ids=["peisa"])
async def test_legacy_entities_keep_their_names(hass, entry):
    # The climate entity, a built-in one, a catalog one and a derived one
    expected = {
        "climate.heat_pump": "Heat pump",
        "binary_sensor.heat_pump_fault": "Heat pump Fault",
        "sensor.heat_pump_inlet_water_temp_t02": "Heat pump Inlet water Temp. [T02]",
        "sensor.heat_pump_water_dt": "Heat pump Water ΔT",
    }

    names = {entity_id: hass.states.get(entity_id).name for entity_id in expected}

    assert names == expected


async def test_changing_the_api_type_in_a_flow_leaves_no_legacy_descriptions(hass):
    # A config flow initializes the same manager on each submission
    config_manager = AquaTempConfigManager(hass, None)

    await config_manager.initialize({"api_type": "aqua_temp_old"})
    await config_manager.initialize({"api_type": "aqua_temp"})

    profile = config_manager.device_profiles.for_product("default")
    [translation_key] = [
        description.translation_key
        for description in config_manager.get_entity_descriptions(profile)
        if description.key == "T02"
    ]
    assert translation_key == "default_t02"
