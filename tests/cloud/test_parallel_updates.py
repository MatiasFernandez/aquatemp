"""Several devices on one account are read at the same time."""

import asyncio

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
    """One device's token is rejected while the other's read is slow."""
    events = []
    is_first_poll = True

    async def answer(url, **kwargs):
        nonlocal is_first_poll

        if kwargs["json"]["deviceCode"] == DEVICE_CODE and is_first_poll:
            is_first_poll = False
            raise InvalidTokenError("rejected")

        await asyncio.sleep(0.05)
        events.append((kwargs["json"]["deviceCode"], [e for e, _ in wire].count(LOGIN)))

    cloud.post(
        DATA_URL,
        payload=load_fixture(api_type, DATA_IDLE),
        callback=answer,
        repeat=True,
    )

    await api.update()

    # The slow read ends before the second login; then both are read again
    assert events[0] == (SHARED_DEVICE_CODE, 1)
    assert sorted(events[1:]) == [(DEVICE_CODE, 2), (SHARED_DEVICE_CODE, 2)]


@cloud_with(RESPONSES | {DATA: DATA_IDLE, STATUS: 500})
async def test_devices_failing_every_attempt_raise(api, wire):
    with pytest.raises(Exception, match="500"):
        await api.update()

    asked = [body["deviceCode"] for endpoint, body in wire if endpoint == STATUS]
    assert sorted(asked) == [DEVICE_CODE] * 3 + [SHARED_DEVICE_CODE] * 3
