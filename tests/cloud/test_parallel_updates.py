"""Several devices on one account are read at the same time."""

import asyncio
import logging

from aiohttp import ClientResponseError
import pytest

from custom_components.aqua_temp.cloud.exceptions import InvalidTokenError

from .mock_cloud import DATA, DATA_IDLE, DEVICE_CODE, cloud_with, load_fixture

# Literal on purpose: the expected values must not come from the config under test
LOGIN = "app/user/login"
STATUS = "app/device/getDeviceStatus"
DATA_URL = "https://cloud.linked-go.com:449/crmservice/api/app/device/v5/getDataByCode"
SHARED_APPECT = "app/device/getMyAppectDeviceShareDataList"

SHARED_DEVICE_CODE = "000000000002"

RESPONSES = {SHARED_APPECT: "synthetic/device_list_shared"}


@pytest.fixture
def cloud_responses() -> dict:
    return RESPONSES


async def test_devices_are_read_at_the_same_time(api, cloud, api_type):
    both_waiting = asyncio.Barrier(2)

    async def answer_once_both_asked(url, **kwargs):
        await both_waiting.wait()

    cloud.post(
        DATA_URL,
        payload=load_fixture(api_type, DATA_IDLE),
        callback=answer_once_both_asked,
        repeat=True,
    )

    # Read one after another, the first would wait for the second forever
    async with asyncio.timeout(5):
        await api.update()

    assert {
        code: api.get_device_data(code)["T02"]
        for code in (DEVICE_CODE, SHARED_DEVICE_CODE)
    } == {DEVICE_CODE: "12.5", SHARED_DEVICE_CODE: "12.5"}


async def test_a_retry_waits_for_the_other_device(api, cloud, api_type, wire):
    """One device's token is rejected while the other is still being read."""
    rejected_read = asyncio.get_running_loop().create_future()

    async def answer(url, **kwargs):
        if kwargs["json"]["deviceCode"] == DEVICE_CODE and not rejected_read.done():
            rejected_read.set_result(asyncio.current_task())
            raise InvalidTokenError("rejected")

        # Go on only once the rejected read is over. A retry that didn't wait
        # for this one would log in first
        await asyncio.wait({await rejected_read})

    cloud.post(
        DATA_URL,
        payload=load_fixture(api_type, DATA_IDLE),
        callback=answer,
        repeat=True,
    )
    wire.clear()

    # Read one after another, the rejected read would wait for itself forever
    async with asyncio.timeout(5):
        await api.update()

    # The status is the last request of a read
    steps = [
        LOGIN if endpoint == LOGIN else body["deviceCode"]
        for endpoint, body in wire
        if endpoint in (LOGIN, STATUS)
    ]
    assert steps[:2] == [SHARED_DEVICE_CODE, LOGIN]
    assert sorted(steps[2:]) == [DEVICE_CODE, SHARED_DEVICE_CODE]


@cloud_with(RESPONSES | {DATA: DATA_IDLE, STATUS: 500})
async def test_devices_failing_every_attempt_raise(api, wire):
    with pytest.raises(Exception, match="500"):
        await api.update()

    asked = [body["deviceCode"] for endpoint, body in wire if endpoint == STATUS]
    assert sorted(asked) == [DEVICE_CODE] * 3 + [SHARED_DEVICE_CODE] * 3


@cloud_with(RESPONSES | {DATA: DATA_IDLE, STATUS: 500})
async def test_debug_log_has_every_failing_device_without_the_token(api, caplog):
    with (
        caplog.at_level(logging.DEBUG),
        pytest.raises(ClientResponseError, match="500"),
    ):
        await api.update()

    for code in (DEVICE_CODE, SHARED_DEVICE_CODE):
        assert f"Failed to update device {code}, Error: ClientResponseError: 500" in (
            caplog.text
        )

    # The one synthetic/login.json hands out
    assert "test-token" not in caplog.text
