"""Config entries as older versions stored them, set up on a real Home Assistant:
what the migration turns them into, and which ones it leaves alone."""

import pytest

from custom_components.aqua_temp.common.consts import DOMAIN
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from tests.cloud.mock_cloud import cloud_with
from tests.harness import MockConfigEntry

from .conftest import add_entry

# Literal on purpose: the expected values must not come from the config under test
LOGIN = "app/user/login"
LEGACY_RESPONSES = {
    "app/device/getDataByCode": "synthetic/get_data_by_code",
    "app/device/getDeviceStatus": "synthetic/device_status",
    "device/sendDevicePassthroughInstruction": "synthetic/passthrough_success",
}


async def set_up_offline(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Set the entry up before Home Assistant starts, when the integration
    doesn't call the cloud yet."""
    hass.set_state(CoreState.not_running)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def stored_format(entry: MockConfigEntry) -> tuple[int, int, str | None, dict]:
    return (
        entry.version,
        entry.minor_version,
        entry.data.get("api_type"),
        dict(entry.options),
    )


@pytest.mark.parametrize(
    ("api_type", "options", "expected"),
    [
        # A new entry in either version, or Configure saved in 3.0.43
        pytest.param("aqua_temp", {}, "aqua_temp", id="data-aqua-temp"),
        pytest.param("hi_temp", {}, "hi_temp", id="data-hitemp"),
        pytest.param("aqua_temp_old", {}, "aqua_temp_old", id="data-legacy"),
        # Configure saved in 3.0.37
        pytest.param(
            None, {"api_type": "aqua_temp"}, "aqua_temp", id="options-aqua-temp"
        ),
        pytest.param(None, {"api_type": "hi_temp"}, "hi_temp", id="options-hitemp"),
        pytest.param(
            None, {"api_type": "aqua_temp_old"}, "aqua_temp_old", id="options-legacy"
        ),
        pytest.param(
            "hi_temp", {"api_type": "aqua_temp_old"}, "hi_temp", id="data-and-options"
        ),
        pytest.param(None, {}, "aqua_temp", id="nowhere"),
        # Numbers, from before the types had names
        pytest.param("1", {}, "aqua_temp", id="data-1"),
        pytest.param("2", {}, "hi_temp", id="data-2"),
        pytest.param("99", {}, "aqua_temp_old", id="data-99"),
        pytest.param(None, {"api_type": "1"}, "aqua_temp", id="options-1"),
        pytest.param(None, {"api_type": "2"}, "hi_temp", id="options-2"),
        pytest.param(None, {"api_type": "99"}, "aqua_temp_old", id="options-99"),
    ],
)
async def test_api_type_ends_up_in_the_data(hass, api_type, options, expected):
    entry = await add_entry(hass, api_type, options=options, minor_version=1)

    await set_up_offline(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert stored_format(entry) == (1, 2, expected, {})


async def test_migration_keeps_everything_else(hass):
    entry = await add_entry(
        hass,
        None,
        options={"api_type": "hi_temp", "update_interval": 60},
        minor_version=1,
    )
    title, data = entry.title, dict(entry.data)

    await set_up_offline(hass, entry)

    assert entry.title == title
    assert entry.data == data | {"api_type": "hi_temp"}
    assert entry.options == {"update_interval": 60}


@pytest.mark.parametrize("api_type", ["aqua_temp_old"])
@cloud_with(LEGACY_RESPONSES)
async def test_restored_api_type_is_the_one_logged_in_with(hass, api_type, cloud, wire):
    entry = await add_entry(hass, None, options={"api_type": api_type}, minor_version=1)

    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Only this API type's host is mocked
    assert entry.state is ConfigEntryState.LOADED
    assert wire[0][0] == LOGIN


@pytest.mark.parametrize(
    ("api_type", "options", "messages"),
    [
        pytest.param(
            None,
            {"api_type": "99"},
            [
                "Restored the API type of Aqua Temp to aqua_temp_old, "
                "which an older version had stored where it wasn't used"
            ],
            id="only-in-the-options",
        ),
        pytest.param("hi_temp", {"api_type": "99"}, [], id="already-in-the-data"),
        pytest.param(None, {}, [], id="nowhere"),
    ],
)
async def test_restoring_the_api_type_is_logged(
    hass, caplog, api_type, options, messages
):
    entry = await add_entry(hass, api_type, options=options, minor_version=1)

    await set_up_offline(hass, entry)

    assert [
        record.getMessage()
        for record in caplog.records
        if record.name == "custom_components.aqua_temp.migrations"
    ] == messages


@pytest.mark.parametrize("minor_version", [2, 3])
async def test_current_and_newer_entries_are_left_as_they_are(hass, minor_version):
    options = {"api_type": "aqua_temp_old"}
    entry = await add_entry(
        hass, "hi_temp", options=options, minor_version=minor_version
    )

    await set_up_offline(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert stored_format(entry) == (1, minor_version, "hi_temp", options)


async def test_entry_of_a_newer_major_version_is_not_loaded(hass):
    entry = await add_entry(hass, "hi_temp", version=2, minor_version=1)

    await set_up_offline(hass, entry)

    assert entry.state is ConfigEntryState.MIGRATION_ERROR
    assert stored_format(entry) == (2, 1, "hi_temp", {})


async def test_new_entry_is_created_in_the_current_format(hass, api_type, cloud):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "username": "test@example.com",
            "password": "test-password",
            "api_type": api_type,
        },
    )
    await hass.async_block_till_done()

    [entry] = hass.config_entries.async_entries(DOMAIN)
    assert stored_format(entry) == (1, 2, api_type, {})
