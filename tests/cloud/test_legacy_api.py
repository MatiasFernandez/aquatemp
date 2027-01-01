"""The legacy Aqua Temp API type: its own host and .json suffix, snake_case
field names, a keep-alive instruction before each read, and an offline status
that isn't acted on."""

import json
import logging
from pathlib import Path

import pytest
from yarl import URL

from custom_components.aqua_temp.cloud.api_types import APIType
from custom_components.aqua_temp.cloud.client import DeviceMeta
from custom_components.aqua_temp.cloud.consts import PRODUCT_IDS

from .mock_cloud import DEVICE_CODE, cloud_with, load_fixture

# Literal on purpose: the expected values must not come from the config under test
LOGIN = "app/user/login"
REGISTERED = "app/device/deviceList"
SHARED_TOBE = "app/device/getMyTobeAppectDeviceShareDataList"
SHARED_APPECT = "app/device/getMyAppectDeviceShareDataList"
DATA = "app/device/getDataByCode"
STATUS = "app/device/getDeviceStatus"
CONTROL = "app/device/control"
KEEP_ALIVE = "device/sendDevicePassthroughInstruction"
LOGIN_URL = URL(f"https://cloud.linked-go.com/cloudservice/api/{LOGIN}.json")

DEFAULT_PROFILE = (
    Path(__file__).parents[2]
    / "custom_components/aqua_temp/cloud/legacy/profiles"
    / "entity_description.default.json"
)

# MD5 of test-password
PASSWORD_HASH = "dfb450efddbb5387197c84460623675b"

RESPONSES = {
    DATA: "synthetic/get_data_by_code",
    STATUS: "synthetic/device_status",
    KEEP_ALIVE: "synthetic/passthrough_success",
}


@pytest.fixture
def api_type() -> str:
    return str(APIType.AquaTempOld)


@pytest.fixture
def cloud_responses() -> dict:
    return RESPONSES


def device_list_with_secret() -> dict:
    payload = load_fixture(APIType.AquaTempOld, "synthetic/device_list")
    # Made up, named as this backend would name it
    payload["object_result"][0]["device_secret"] = "made-up-device-secret"

    return payload


@cloud_with(RESPONSES | {REGISTERED: device_list_with_secret()})
async def test_debug_log_hides_the_device_secret(client, caplog):
    with caplog.at_level(logging.DEBUG):
        await client.initialize(throw_error=True)

    assert "made-up-device-secret" not in caplog.text
    assert "'device_secret': '<redacted>'" in caplog.text


async def test_login_posts_to_the_legacy_host(client, cloud, wire):
    await client.initialize(throw_error=True)

    assert ("POST", LOGIN_URL) in cloud.requests
    assert wire[0] == (
        LOGIN,
        {"user_name": "test@example.com", "password": PASSWORD_HASH},
    )


async def test_device_lists_use_snake_case_fields(client, wire):
    await client.initialize(throw_error=True)

    assert [request for request in wire if request[0] != LOGIN][1:] == [
        (REGISTERED, {"product_ids": PRODUCT_IDS, "page_index": 1, "page_size": 999}),
        (SHARED_TOBE, {"product_ids": PRODUCT_IDS, "to_user": "test-user"}),
        (
            SHARED_APPECT,
            {
                "product_ids": PRODUCT_IDS,
                "to_user": "test-user",
                "page_index": 1,
                "page_size": 999,
            },
        ),
    ]
    assert client.get_device_meta(DEVICE_CODE) == DeviceMeta(
        nickname="Heat pump",
        device_id=None,
        model=None,
        product_id="1132174963097280512",
    )


async def test_each_read_follows_a_keep_alive(api, wire):
    wire.clear()

    await api.update()

    assert [endpoint for endpoint, _ in wire] == [KEEP_ALIVE, DATA, STATUS]
    assert wire[0][1] == {
        "device_code": DEVICE_CODE,
        "query_instruction": "630300040001CD89",
    }


async def test_data_request_uses_snake_case_fields(api, wire):
    wire.clear()

    await api.update()

    [data_request] = [body for endpoint, body in wire if endpoint == DATA]
    profile = [item["key"] for item in json.loads(DEFAULT_PROFILE.read_text())]
    assert data_request == {
        "device_code": DEVICE_CODE,
        "protocal_codes": ["Mode", *profile],
    }


@cloud_with(RESPONSES | {KEEP_ALIVE: "synthetic/error_generic"})
async def test_failed_keep_alive_is_logged_and_the_read_goes_on(api, wire, caplog):
    wire.clear()

    with caplog.at_level(logging.ERROR):
        await api.update()

    assert [endpoint for endpoint, _ in wire] == [KEEP_ALIVE, DATA, STATUS]
    assert "Failed to send passthrough instruction, Error: Failed" in caplog.text
    assert api.get_device_data(DEVICE_CODE)["T02"] == "13.0"


async def test_reported_values_become_device_state(api):
    await api.update()

    assert {
        "power": api.get_device_power(DEVICE_CODE),
        "hvac_mode": api.get_device_hvac_mode(DEVICE_CODE),
        "current": api.get_device_current_temperature(DEVICE_CODE),
        "target": api.get_device_target_temperature(DEVICE_CODE),
    } == {"power": True, "hvac_mode": "heat", "current": 13.0, "target": 28.0}


@cloud_with(
    RESPONSES
    | {
        STATUS: "synthetic/device_status_offline",
        CONTROL: {"error_code": "0", "error_msg": "Success", "object_result": None},
    }
)
async def test_write_is_sent_although_the_cloud_reports_offline(api, wire):
    await api.update()
    wire.clear()

    await api.set_temperature(DEVICE_CODE, 26.5)

    assert [endpoint for endpoint, _ in wire] == [CONTROL]


@cloud_with(RESPONSES | {STATUS: "synthetic/device_status_offline"})
async def test_offline_status_is_still_reported(api):
    await api.update()

    assert api.get_device_data(DEVICE_CODE)["device_status"] == "OFFLINE"
