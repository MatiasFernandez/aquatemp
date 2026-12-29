"""What a legacy (aqua_temp_old) config entry does today, right or wrong, against
the committed reference: every request it sends and the entities it sets up.

It runs an account through Home Assistant for every product known when the
reference was written and an unknown one, and through errors and unusual answers
for one product.

- Requests must match in order, down to the order of the codes, headers included
  except Home Assistant's User-Agent. The order of a body's fields doesn't count,
  and the product ids sent to discover devices may gain entries.
- Entities must keep their unique id, entity id, state and unit, and the climate
  its modes, action and temperatures. New entities are ignored, and names and
  categories aren't compared.

The cloud's answers are written by hand, as no legacy account was recorded: this
shows what the integration sends, not what the real cloud accepts.

tests/AGENTS.md says when the reference may be rewritten.
"""

from copy import deepcopy
from dataclasses import dataclass, field
from datetime import timedelta
import re
from unittest.mock import AsyncMock, patch
from zlib import crc32

from aiohttp import ClientConnectionError
from aioresponses import CallbackResult, aioresponses
import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import REQUEST_REFRESH_DEFAULT_COOLDOWN
from tests.cloud.mock_cloud import DEVICE_CODE, load_fixture
from tests.harness import MockConfigEntry, async_fire_time_changed
from utils.common.profile_references import PRODUCT_IDS, UNKNOWN_PRODUCT_ID

from .conftest import add_entry
from .legacy_reference import differences, load_reference, write_reference

# Literal on purpose: the expected values must not come from the config under test
API_TYPE = "aqua_temp_old"
URL = "https://cloud.linked-go.com/cloudservice/api/"
LOGIN = "app/user/login"
USER_INFO = "app/user/getUserInfo"
REGISTERED = "app/device/deviceList"
SHARED_TOBE = "app/device/getMyTobeAppectDeviceShareDataList"
SHARED_APPECT = "app/device/getMyAppectDeviceShareDataList"
KEEP_ALIVE = "device/sendDevicePassthroughInstruction"
DATA = "app/device/getDataByCode"
STATUS = "app/device/getDeviceStatus"
FAULT = "app/device/getFaultDataByDeviceCode"
CONTROL = "app/device/control"
CONTENT_TYPE = {"Content-Type": "application/json; charset=utf-8"}

POLL_INTERVAL = 300

DEFAULT_PRODUCT = "1132174963097280512"
HITEMP = "1245226668902080512"

TARGET_TEMPERATURE = 26.5

WRITE_OPTION = "--write-legacy-reference"

# Its results go by product, and the other tests' by scenario
PRODUCT_TEST = "test_product_is_read_and_controlled_as_before"


@dataclass(frozen=True)
class ProductCodes:
    """How a product reports its power and mode, and the values of the codes
    that need a plausible one."""

    power: str
    mode: str
    modes: dict[str, str]
    values: dict[str, str]
    # Codes the cloud answers although the integration doesn't request them
    unrequested: tuple[str, ...] = ()


DEFAULT_CODES = ProductCodes(
    power="Power",
    mode="Mode",
    modes={"cool": "0", "heat": "1", "auto": "2"},
    values={
        "Manual-mute": "0",
        "R01": "27.0",
        "R02": "28.0",
        "R03": "26.0",
        "R08": "8.0",
        "R09": "33.0",
        "R10": "15.0",
        "R11": "35.0",
        # Compressor speed: running at 40 of 80 Hz heating or 60 Hz cooling
        "O07": "40",
        "H08": "80",
        "H09": "60",
        "H12": "1",
    },
)

HITEMP_CODES = ProductCodes(
    power="MO6",
    mode="mode_real",
    modes={"heat": "0"},
    # T02 and T03 are its minimum and maximum target temperatures
    values={"M17": "1", "R01": "27.0", "T02": "10.0", "T03": "40.0"},
    # Possible bug: its power, mode and fan codes are never requested, and its
    # climate entity can't update without the mode. Answered here all the same,
    # to cover how it is controlled
    unrequested=("MO6", "mode_real", "M17"),
)


def product_codes(product_id: str) -> ProductCodes:
    return HITEMP_CODES if product_id == HITEMP else DEFAULT_CODES


def made_up_value(code: str) -> str:
    """A number of its own for each code, so that a mix-up between two shows."""
    return str(crc32(code.encode()) % 1000 / 10)


def success(object_result) -> dict:
    return {"error_code": "0", "error_msg": "Success", "object_result": object_result}


EXPIRED_TOKEN = {
    "error_code": "-100",
    "error_msg": "Token expired",
    "object_result": None,
}


@dataclass
class LegacyCloud:
    """A legacy account with one heat pump, online, on and heating at first.

    Controls are accepted but not applied, so a test sets what it needs. A
    request with a token other than the last login's is answered as expired.
    """

    product_id: str = DEFAULT_PRODUCT
    listed_by: str | None = REGISTERED
    # The only codes the heat pump knows, or None when it knows them all
    known_values: dict[str, str] | None = None
    # What it adds to the answer for a code it doesn't know
    unknown_code_fields: dict = field(default_factory=dict)
    status: dict = field(
        default_factory=lambda: {"is_fault": False, "status": "ONLINE"}
    )
    faults: list = field(default_factory=list)
    # Answers in place of the usual ones, by endpoint: a payload, an HTTP
    # error status or an exception
    overrides: dict = field(default_factory=dict)

    requests: list[dict] = field(default_factory=list)
    logins: int = 0
    token: str | None = None

    def __post_init__(self):
        self.codes = product_codes(self.product_id)
        self.turn_on("heat")

    def turn_on(self, mode: str):
        self.power_and_mode = {
            self.codes.power: "1",
            self.codes.mode: self.codes.modes[mode],
        }

    def turn_off(self):
        self.power_and_mode[self.codes.power] = "0"

    def expire_token(self):
        self.token = None

    def answer(self, url, **kwargs) -> CallbackResult:
        endpoint = str(url).removeprefix(URL).removesuffix(".json")
        body = deepcopy(kwargs["json"])
        # Without Home Assistant's own, which carries its version
        headers = {
            name: value
            for name, value in kwargs["headers"].items()
            if name != "User-Agent"
        }

        request = {endpoint: body}

        # Left out when they are the usual ones, as nearly always
        if headers != self._usual_headers(endpoint):
            request["headers"] = headers

        self.requests.append(request)

        response = self.overrides.get(endpoint)

        if response is None:
            response = self._usual_answer(endpoint, body, headers.get("x-token"))

        if isinstance(response, Exception):
            raise response

        if isinstance(response, int):
            return CallbackResult(status=response)

        return CallbackResult(payload=response)

    def _usual_headers(self, endpoint: str) -> dict:
        """Those of a request with the last login's token, expired or not."""
        token = {} if endpoint == LOGIN else {"x-token": f"token-{self.logins}"}

        return CONTENT_TYPE | token

    def _usual_answer(self, endpoint: str, body: dict, token: str | None) -> dict:
        if endpoint == LOGIN:
            self.logins += 1
            self.token = f"token-{self.logins}"

            return success({"x-token": self.token})

        if token != self.token:
            return EXPIRED_TOKEN

        if endpoint in (REGISTERED, SHARED_TOBE, SHARED_APPECT):
            return self._device_list(endpoint, body)

        return {
            USER_INFO: lambda: load_fixture(API_TYPE, "synthetic/user_info"),
            KEEP_ALIVE: lambda: success(None),
            DATA: lambda: success(self._data(body["protocal_codes"])),
            STATUS: lambda: success(self.status),
            FAULT: lambda: success(self.faults),
            CONTROL: lambda: success(None),
        }[endpoint]()

    def _device_list(self, endpoint: str, body: dict) -> dict:
        devices = load_fixture(API_TYPE, "synthetic/device_list")
        devices["object_result"][0]["product_id"] = self.product_id
        is_asked_for = self.product_id in body.get("product_ids", [self.product_id])

        return devices if endpoint == self.listed_by and is_asked_for else success([])

    def _data(self, requested: list[str]) -> list[dict]:
        if self.known_values is not None:
            return [
                {"code": code, "value": self.known_values[code]}
                if code in self.known_values
                else {"code": code, "value": ""} | self.unknown_code_fields
                for code in requested
            ]

        values = self.codes.values | self.power_and_mode

        return [
            {"code": code, "value": values.get(code, made_up_value(code))}
            for code in (*requested, *self.codes.unrequested)
        ]


class LegacyAccount:
    """A legacy config entry in Home Assistant, used as its owner would."""

    def __init__(self, hass: HomeAssistant, cloud: LegacyCloud, freezer):
        self.hass = hass
        self.cloud = cloud
        self._freezer = freezer
        self._entry: MockConfigEntry | None = None
        self._entities_at_setup: dict[str, str] = {}

    async def set_up(self) -> dict:
        self._entry = await add_entry(self.hass, API_TYPE)

        await self.hass.config_entries.async_setup(self._entry.entry_id)
        await self.hass.async_block_till_done()
        await self._wait(REQUEST_REFRESH_DEFAULT_COOLDOWN)

        self._entities_at_setup = self.entities()

        return {"entry": self._entry.state.value, "requests": self._take_requests()}

    async def poll(self) -> dict:
        """Wait for the next poll: its requests, and the entities it leaves
        different from how setup left them."""
        await self._wait(POLL_INTERVAL)

        return {"requests": self._take_requests()} | self._changes()

    async def call(self, service: str, **data) -> dict:
        """Call a climate service: the requests, the poll after it included, the
        error it fails with, and the entities that change."""
        result = {}

        try:
            await self.hass.services.async_call(
                "climate",
                service,
                {"entity_id": self._climate_id()} | data,
                blocking=True,
            )

        except Exception as ex:
            # The error's class, or the message shown for Home Assistant's own
            key = ex.translation_key if isinstance(ex, HomeAssistantError) else None
            result["error"] = key or type(ex).__name__

        await self._wait(REQUEST_REFRESH_DEFAULT_COOLDOWN)

        return result | {"requests": self._take_requests()} | self._changes()

    async def set_temperature(self) -> dict:
        return await self.call("set_temperature", temperature=TARGET_TEMPERATURE)

    def entities(self) -> dict[str, str]:
        """Each entity's id, state and unit, by unique id."""
        entries = er.async_entries_for_config_entry(
            er.async_get(self.hass), self._entry.entry_id
        )

        return {
            entry.unique_id: f"{entry.entity_id}: {self._shown(entry.entity_id)}"
            for entry in sorted(entries, key=lambda entry: entry.unique_id)
        }

    def climate(self) -> dict:
        state = self.hass.states.get(self._climate_id())

        return {"state": state.state} | {
            attribute: state.attributes.get(attribute)
            for attribute in (
                "hvac_modes",
                "hvac_action",
                "fan_modes",
                "fan_mode",
                "current_temperature",
                "temperature",
                "min_temp",
                "max_temp",
            )
        }

    def _shown(self, entity_id: str) -> str:
        state = self.hass.states.get(entity_id)

        if state is None:
            return "no state"

        details = [
            state.state,
            state.attributes.get("unit_of_measurement"),
            # What the fault sensor says the fault is
            state.attributes.get("fault"),
        ]

        return " ".join(detail for detail in details if detail is not None)

    def _changes(self) -> dict:
        now = self.entities()
        unavailable = [
            unique_id for unique_id, shown in now.items() if ": unavailable" in shown
        ]

        # Shorter than listing the unavailable ones: nearly all are at once
        if unavailable:
            return {
                "still_available": [
                    unique_id for unique_id in now if unique_id not in unavailable
                ]
            }

        changes = {
            unique_id: shown
            for unique_id, shown in now.items()
            if shown != self._entities_at_setup.get(unique_id)
        }

        return {"changes": changes} if changes else {}

    def _climate_id(self) -> str:
        return er.async_get(self.hass).async_get_entity_id(
            "climate", "aqua_temp", f"aqua_temp_climate_mode_{DEVICE_CODE}"
        )

    async def _wait(self, seconds: float):
        self._freezer.tick(timedelta(seconds=seconds))
        async_fire_time_changed(self.hass)
        await self.hass.async_block_till_done()

    def _take_requests(self) -> list[dict]:
        requests = list(self.cloud.requests)
        self.cloud.requests.clear()

        return requests


@pytest.fixture
def legacy_cloud(request) -> LegacyCloud:
    """The account's cloud; parametrize it indirectly to change the account."""
    return LegacyCloud(**getattr(request, "param", {}))


@pytest.fixture
def account(hass, freezer, legacy_cloud):
    with (
        # No point waiting between retries
        patch("custom_components.aqua_temp.cloud.client.sleep", new=AsyncMock()),
        aioresponses() as mocked,
    ):
        mocked.post(
            re.compile(rf"^{re.escape(URL)}.+\.json$"),
            callback=legacy_cloud.answer,
            repeat=True,
        )

        yield LegacyAccount(hass, legacy_cloud, freezer)


def account_with(**fields):
    """Run one test on an account that differs from the usual one."""
    return pytest.mark.parametrize(
        "legacy_cloud", [fields], indirect=True, ids=["account"]
    )


@pytest.fixture(scope="module")
def reference(request):
    """The committed reference; when writing it, what the tests fill in."""
    if not request.config.getoption(WRITE_OPTION):
        yield load_reference()

        return

    written = {"products": {}, "scenarios": {}}

    yield written

    # A failed or partial run would leave results out
    scenarios = {
        name.removeprefix("test_")
        for name in vars(request.module)
        if name.startswith("test_") and name != PRODUCT_TEST
    }

    if (
        request.session.testsfailed
        or written["products"].keys() != {*PRODUCT_IDS, UNKNOWN_PRODUCT_ID}
        or written["scenarios"].keys() != scenarios
    ):
        pytest.fail(f"{WRITE_OPTION} needs every test of the file to run and pass")

    write_reference(**written)


@pytest.fixture
def matches_reference(request, reference):
    """Compare parts of the test's result with the reference's, or write them.

    Fails on the first part that differs, as the next ones usually follow from
    it.
    """
    if "product_id" in request.fixturenames:
        section, name = "products", request.getfixturevalue("product_id")

    else:
        section = "scenarios"
        name = request.node.originalname.removeprefix("test_")

    def check(**parts):
        if request.config.getoption(WRITE_OPTION):
            reference[section].setdefault(name, {}).update(parts)

            return

        for part, actual in parts.items():
            diff = differences(
                part,
                reference[section][name],
                actual,
                reference["products"][DEFAULT_PRODUCT],
            )

            if diff:
                pytest.fail(
                    "Legacy accounts no longer behave as in the reference. Unless "
                    "the change is meant to reach them, fix the code; see "
                    f"tests/AGENTS.md\n{diff}",
                    pytrace=False,
                )

    return check


def pytest_generate_tests(metafunc):
    """Each product in the reference, so that a product added later needs no
    entry; every known one and an unknown one when writing it."""
    if "product_id" not in metafunc.fixturenames:
        return

    product_ids = (
        [*PRODUCT_IDS, UNKNOWN_PRODUCT_ID]
        if metafunc.config.getoption(WRITE_OPTION)
        else list(load_reference()["products"])
    )

    metafunc.parametrize(
        ("product_id", "legacy_cloud"),
        [(product_id, {"product_id": product_id}) for product_id in product_ids],
        indirect=["legacy_cloud"],
        ids=product_ids,
    )


async def test_product_is_read_and_controlled_as_before(
    account, legacy_cloud, matches_reference, product_id
):
    matches_reference(setup=await account.set_up())
    matches_reference(polls=[await account.poll(), await account.poll()])
    matches_reference(entities=account.entities())

    climate = {}

    for mode in legacy_cloud.codes.modes:
        legacy_cloud.turn_on(mode)
        climate[f"on in {mode}"] = await account.poll() | account.climate()

    legacy_cloud.turn_on("heat")
    legacy_cloud.turn_off()
    climate["off"] = await account.poll() | account.climate()

    matches_reference(climate=climate)

    hvac_modes = climate["off"]["hvac_modes"]
    # From off, as the heat pump is now
    controls = {
        f"off: to {mode}": await account.call("set_hvac_mode", hvac_mode=mode)
        for mode in hvac_modes
    }

    for mode in legacy_cloud.codes.modes:
        legacy_cloud.turn_on(mode)
        controls[f"turned on in {mode}"] = await account.poll()
        controls[f"on in {mode}: set temperature"] = await account.set_temperature()

    legacy_cloud.turn_on("heat")
    controls["back in heat"] = await account.poll()

    # Possible bug: changing the mode also writes the target temperature of the
    # mode being left
    for mode in hvac_modes:
        controls[f"on in heat: to {mode}"] = await account.call(
            "set_hvac_mode", hvac_mode=mode
        )

    for fan_mode in climate["off"]["fan_modes"]:
        controls[f"on in heat: fan {fan_mode}"] = await account.call(
            "set_fan_mode", fan_mode=fan_mode
        )

    matches_reference(controls=controls)


async def test_fault(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.status = {"is_fault": True, "status": "ONLINE"}
    legacy_cloud.faults = [{"description": "Water flow failure"}]

    # Possible bug: the Fault sensor stays off, only its attribute tells
    matches_reference(poll=await account.poll())


async def test_no_fault_as_a_string(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.status = {"is_fault": "False", "status": "ONLINE"}

    # Possible bug: any string reads as a fault, so the fault is asked for
    matches_reference(poll=await account.poll())


async def test_refused_control(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.overrides[CONTROL] = load_fixture(API_TYPE, "synthetic/error_generic")

    matches_reference(control=await account.set_temperature())


async def test_control_timing_out(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.overrides[CONTROL] = TimeoutError()

    matches_reference(control=await account.set_temperature())


async def test_control_with_a_connection_error(
    account, legacy_cloud, matches_reference
):
    await account.set_up()

    legacy_cloud.overrides[CONTROL] = ClientConnectionError()

    matches_reference(control=await account.set_temperature())


async def test_token_expired_on_a_control(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.expire_token()

    matches_reference(control=await account.set_temperature())


async def test_token_expired_on_a_poll(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.expire_token()

    matches_reference(poll=await account.poll())


async def test_server_error_on_a_poll(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.overrides[DATA] = 500
    failed_poll = await account.poll()
    del legacy_cloud.overrides[DATA]

    matches_reference(failed_poll=failed_poll, next_poll=await account.poll())


async def test_failed_keep_alive(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.overrides[KEEP_ALIVE] = load_fixture(
        API_TYPE, "synthetic/error_generic"
    )

    matches_reference(poll=await account.poll())


async def test_offline(account, legacy_cloud, matches_reference):
    await account.set_up()

    legacy_cloud.status = {"is_fault": False, "status": "OFFLINE"}

    matches_reference(
        poll=await account.poll(), control=await account.set_temperature()
    )


KNOWN_VALUES = {
    item["code"]: item["value"]
    for item in load_fixture(API_TYPE, "synthetic/get_data_by_code")["object_result"]
}


@account_with(known_values=KNOWN_VALUES, unknown_code_fields={"dataType": ""})
async def test_unknown_codes_with_an_empty_type(account, matches_reference):
    setup = await account.set_up()

    matches_reference(
        setup=setup, poll=await account.poll(), entities=account.entities()
    )


@account_with(known_values=KNOWN_VALUES)
async def test_unknown_codes_without_a_type(account, matches_reference):
    setup = await account.set_up()

    matches_reference(
        setup=setup, poll=await account.poll(), entities=account.entities()
    )


@account_with(listed_by=SHARED_APPECT)
async def test_shared_device(account, matches_reference):
    setup = await account.set_up()

    # Its entities are those of a registered one
    matches_reference(setup=setup, poll=await account.poll(), climate=account.climate())


@account_with(listed_by=None)
async def test_no_devices(account, matches_reference):
    setup = await account.set_up()

    # Possible bug: devices are only looked for after a login, so one added to
    # the account later isn't found
    matches_reference(
        setup=setup, poll=await account.poll(), entities=account.entities()
    )


@account_with(overrides={LOGIN: success({})})
async def test_rejected_login(account, matches_reference):
    setup = await account.set_up()

    matches_reference(setup=setup, entities=account.entities())
