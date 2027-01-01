"""The diagnostics of a legacy (aqua_temp_old) account hide its private data,
which its backend would name in snake_case."""

import json

import pytest

from custom_components.aqua_temp.diagnostics import async_get_config_entry_diagnostics
from tests.cloud.mock_cloud import load_fixture

# Made up, as no legacy account was recorded: the names are the snake_case forms
# of the fields the current backend sends
PRIVATE_DATA = {
    "device_secret": "0123456789abcdef0123456789abcdef",
    "access_key": "made-up-access-key",
    "user_id": "made-up-user-id",
    "user_name": "made-up-user-name",
    "nick_name": "made-up-nickname",
    "real_name": "Made Up Real Name",
    "email": "owner@example.com",
    "user_email": "user@example.com",
    "cust_email": "customer@example.com",
    "phone_number": "+10000000001",
    "customer_phone": "+10000000002",
}


def with_private_data(name: str) -> dict:
    """The fixture, with the private data in its first result."""
    payload = load_fixture("aqua_temp_old", f"synthetic/{name}")
    result = payload["object_result"]
    result = result[0] if isinstance(result, list) else result
    result |= PRIVATE_DATA

    return payload


@pytest.fixture
def api_type() -> str:
    return "aqua_temp_old"


@pytest.fixture
def cloud_responses() -> dict:
    return {
        "app/user/login": with_private_data("login"),
        "app/device/deviceList": with_private_data("device_list"),
        "app/device/getDataByCode": "synthetic/get_data_by_code",
        "app/device/getDeviceStatus": "synthetic/device_status",
        "device/sendDevicePassthroughInstruction": "synthetic/passthrough_success",
    }


async def test_diagnostics_redact_the_private_fields(hass, entry):
    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    redacted = dict.fromkeys(PRIVATE_DATA, "**REDACTED**")
    [device] = diagnostics["devices"]
    device_data = device["device"]["data"]
    login_details = diagnostics["login-details"]
    assert {key: device_data[key] for key in PRIVATE_DATA} == redacted
    assert {key: login_details[key] for key in PRIVATE_DATA} == redacted
    # The device's own name stays readable
    assert device_data["device_nick_name"] == "Heat pump"
    dumped = json.dumps(diagnostics, default=str)
    assert not [value for value in PRIVATE_DATA.values() if value in dumped]
