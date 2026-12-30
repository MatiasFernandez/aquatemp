"""Setting up an entry of the unsupported legacy API type (aqua_temp_old) logs a
warning asking its user to report themselves."""

import pytest

from custom_components.aqua_temp.common.consts import LEGACY_DISCUSSION_URL
from tests.cloud.mock_cloud import cloud_with, load_fixture

LOGIN = "app/user/login"

# What the legacy host answers to an account it doesn't know
UNKNOWN_ACCOUNT = {
    "error_code": "-1",
    "error_msg": "Error username or password",
    "object_result": None,
}

LEGACY_RESPONSES = {
    "app/device/getDataByCode": "synthetic/get_data_by_code",
    "app/device/getDeviceStatus": "synthetic/device_status",
    "device/sendDevicePassthroughInstruction": "synthetic/passthrough_success",
}

# The HiTemp API type has no fixtures of its own; it shares these names
CURRENT_RESPONSES = {
    endpoint: load_fixture("aqua_temp", name)
    for endpoint, name in {
        LOGIN: "synthetic/login",
        "app/user/getUserInfo": "synthetic/user_info",
        "app/device/deviceList": "synthetic/device_list",
        "app/device/getMyTobeAppectDeviceShareDataList": "synthetic/device_list_empty",
        "app/device/getMyAppectDeviceShareDataList": "synthetic/device_list_empty",
        "app/device/getDeviceStatus": "device_status.online",
        "app/device/getDataByCode": "get_data_by_code.idle",
        "app/device/v5/getDataByCode": "get_data_by_code.v5-idle",
    }.items()
}


def unsupported_warnings(caplog) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.levelname == "WARNING" and "is unsupported" in record.getMessage()
    ]


@pytest.mark.parametrize("api_type", ["aqua_temp_old"])
@cloud_with(LEGACY_RESPONSES)
async def test_legacy_entry_warns_once_per_setup(hass, config_entry, caplog):
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    [warning] = unsupported_warnings(caplog)
    assert "'Aqua Temp'" in warning
    assert LEGACY_DISCUSSION_URL in warning

    caplog.clear()
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()

    assert len(unsupported_warnings(caplog)) == 1


@pytest.mark.parametrize("api_type", ["aqua_temp_old"])
@cloud_with(LEGACY_RESPONSES | {LOGIN: UNKNOWN_ACCOUNT})
async def test_legacy_entry_warns_when_the_login_fails(hass, config_entry, caplog):
    assert not await hass.config_entries.async_setup(config_entry.entry_id)

    assert len(unsupported_warnings(caplog)) == 1


@pytest.mark.parametrize("api_type", ["aqua_temp", "hi_temp"])
@cloud_with(CURRENT_RESPONSES)
async def test_supported_entry_does_not_warn(hass, config_entry, caplog):
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert unsupported_warnings(caplog) == []
