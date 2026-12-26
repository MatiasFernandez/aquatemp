"""Faults: getDeviceStatus decides whether to read the fault, which lands in device data."""

from aiohttp import ClientResponseError
import pytest

from .mock_cloud import DATA, DATA_IDLE, DEVICE_CODE, cloud_with

# Literal on purpose: the expected values must not come from the config under test
STATUS = "app/device/getDeviceStatus"
FAULT = "app/device/getFaultDataByDeviceCode"

RESPONSES = {DATA: DATA_IDLE}


@cloud_with(
    RESPONSES
    | {
        STATUS: "synthetic/device_status_fault",
        FAULT: "synthetic/device_fault",
    }
)
async def test_fault_description_becomes_device_data(api, wire):
    await api.update()

    assert wire[-2:] == [
        (STATUS, {"deviceCode": DEVICE_CODE}),
        (FAULT, {"deviceCode": DEVICE_CODE}),
    ]
    device_data = api.get_device_data(DEVICE_CODE)
    assert (device_data["is_fault"], device_data["fault"]) == (
        True,
        "Water flow failure",
    )


@cloud_with(
    RESPONSES
    | {
        STATUS: ["synthetic/device_status_fault", "device_status.online"],
        FAULT: "synthetic/device_fault",
    }
)
async def test_cleared_fault_is_removed(api, wire):
    await api.update()

    assert api.get_device_data(DEVICE_CODE)["is_fault"] is True
    assert "fault" in api.get_device_data(DEVICE_CODE)

    wire.clear()
    await api.update()

    assert FAULT not in [endpoint for endpoint, _ in wire]
    assert api.get_device_data(DEVICE_CODE)["is_fault"] is False
    assert "fault" not in api.get_device_data(DEVICE_CODE)


@cloud_with(
    RESPONSES
    | {
        STATUS: "synthetic/device_status_fault",
        FAULT: "synthetic/device_fault_empty",
    }
)
async def test_fault_without_records_has_no_description(api):
    await api.update()

    assert api.get_device_data(DEVICE_CODE)["is_fault"] is True
    assert "fault" not in api.get_device_data(DEVICE_CODE)


@cloud_with(RESPONSES | {STATUS: "synthetic/device_status_no_flag"})
async def test_missing_fault_flag_counts_as_no_fault(api, wire):
    await api.update()

    assert FAULT not in [endpoint for endpoint, _ in wire]
    assert api.get_device_data(DEVICE_CODE)["is_fault"] is False


@cloud_with(RESPONSES | {STATUS: "synthetic/device_status_fault", FAULT: 500})
async def test_failed_read_of_the_details_keeps_the_fault(api):
    with pytest.raises(ClientResponseError):
        await api.update()

    device_data = api.get_device_data(DEVICE_CODE)
    assert (device_data["is_fault"], device_data["device_status"]) == (True, "ONLINE")
