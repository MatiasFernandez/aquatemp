"""Setting up a config entry on a real Home Assistant: failures, timing, the
entry's options, and data stored by older versions."""

from datetime import timedelta
import logging
from unittest.mock import AsyncMock, patch

from cryptography.fernet import Fernet
import pytest

from custom_components.aqua_temp.common.consts import CONF_API_TYPE, DOMAIN
from custom_components.aqua_temp.diagnostics import async_get_config_entry_diagnostics
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
from tests.cloud.mock_cloud import DATA, DATA_IDLE, cloud_with
from tests.harness import (
    MockConfigEntry,
    async_fire_time_changed,
)

from .conftest import add_entry

# Literal on purpose: the expected values must not come from the config under test
LOGIN = "app/user/login"
DATA_V1 = "app/device/getDataByCode"
CONFIG_STORE = "aqua_temp.config.json"
LEGACY_KEY_STORE = ".aqua_temp"

RESPONSES = {DATA: DATA_IDLE}


@pytest.fixture
def cloud_responses() -> dict:
    return RESPONSES


async def set_up(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def tick(hass: HomeAssistant, freezer, seconds: float) -> None:
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def entities(hass: HomeAssistant, entry: MockConfigEntry) -> list:
    return er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)


def stored(key: str, data: dict) -> dict:
    """A Home Assistant store file's contents, as hass_storage holds them."""
    return {"version": 1, "minor_version": 1, "key": key, "data": data}


def entry_with_password(hass: HomeAssistant, api_type: str, password: str):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Aqua Temp",
        data={
            CONF_USERNAME: "test@example.com",
            CONF_PASSWORD: password,
            CONF_API_TYPE: api_type,
        },
    )
    entry.add_to_hass(hass)

    return entry


def reauth_flows(hass: HomeAssistant, entry: MockConfigEntry) -> list:
    return list(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


@cloud_with(RESPONSES | {LOGIN: "synthetic/login_rejected"})
async def test_rejected_login_fails_setup_and_asks_to_log_in_again(
    hass, api_type, cloud
):
    entry = await add_entry(hass, api_type)

    await set_up(hass, entry)

    assert (entry.state, len(reauth_flows(hass, entry))) == (
        ConfigEntryState.SETUP_ERROR,
        1,
    )
    assert entities(hass, entry) == []


@cloud_with(RESPONSES | {LOGIN: 500})
async def test_diagnostics_download_after_a_failed_setup(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)
    await set_up(hass, entry)

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["configuration"][CONF_API_TYPE] == api_type
    assert diagnostics["devices"] == []


@cloud_with(RESPONSES | {LOGIN: 500})
async def test_cloud_failing_at_setup_retries_the_setup_later(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)

    await set_up(hass, entry)

    assert (entry.state, reauth_flows(hass, entry)) == (
        ConfigEntryState.SETUP_RETRY,
        [],
    )
    assert entities(hass, entry) == []


@cloud_with(
    RESPONSES
    | {
        LOGIN: [
            "synthetic/login",
            "synthetic/login_rejected",
            "synthetic/login_rejected",
        ],
        DATA: [DATA_IDLE, "synthetic/error_token_expired"],
    }
)
async def test_login_rejected_while_running_asks_to_log_in_again(
    hass, api_type, cloud, freezer
):
    entry = await add_entry(hass, api_type)
    await set_up(hass, entry)

    with patch("custom_components.aqua_temp.cloud.client.sleep", new=AsyncMock()):
        await tick(hass, freezer, 300)

    assert len(reauth_flows(hass, entry)) == 1


async def test_password_the_key_cannot_decrypt_fails_setup(hass, api_type, cloud, wire):
    entry = entry_with_password(hass, api_type, "not-encrypted")

    await set_up(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert wire == []


async def test_unknown_api_type_fails_setup(hass, cloud, wire):
    entry = await add_entry(hass, "unknown")

    await set_up(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert wire == []


@cloud_with(RESPONSES | {LOGIN: [500, "synthetic/login"]})
async def test_cloud_error_at_setup_retries_on_the_first_update(
    hass, api_type, cloud, wire
):
    entry = await add_entry(hass, api_type)

    await set_up(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert [endpoint for endpoint, _ in wire].count(LOGIN) == 2
    assert entities(hass, entry) != []


async def test_entry_without_an_id_takes_its_cloud_account_on_setup(
    hass, api_type, cloud
):
    # Entries created before entries were identified by account have none
    entry = await add_entry(hass, api_type)

    await set_up(hass, entry)

    assert entry.unique_id == "test-user"


async def test_entry_without_an_id_leaves_the_account_to_the_entry_holding_it(
    hass, api_type, cloud
):
    MockConfigEntry(domain=DOMAIN, unique_id="test-user").add_to_hass(hass)
    entry = await add_entry(hass, api_type)

    await set_up(hass, entry)

    assert (entry.state, entry.unique_id) == (ConfigEntryState.LOADED, None)


async def test_setup_before_start_polls_right_away(hass, api_type, cloud, wire):
    # Setup checks the login and reads the devices itself, so a failure shows
    # as a setup retry or a request to log in again instead of later
    hass.set_state(CoreState.not_running)
    entry = await add_entry(hass, api_type)

    await set_up(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert wire[0][0] == LOGIN
    assert entities(hass, entry) != []


async def test_unload_leaves_the_entities_unavailable(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)
    await set_up(hass, entry)

    assert await hass.config_entries.async_unload(entry.entry_id)

    assert entry.state is ConfigEntryState.NOT_LOADED
    # Disabled entities have no state to leave
    assert {
        hass.states.get(entity.entity_id).state
        for entity in entities(hass, entry)
        if not entity.disabled
    } == {"unavailable"}


async def test_entry_option_logs_the_session_token(hass, api_type, cloud, caplog):
    entry = await add_entry(hass, api_type, options={"log_session_token": True})

    with caplog.at_level(logging.WARNING):
        await set_up(hass, entry)

    assert (
        "[session-token] Aqua Temp: CREDENTIAL, do not share. "
        "Valid until the next login. export AQUATEMP_X_TOKEN='test-token'"
    ) in [record.getMessage() for record in caplog.records]


async def test_session_token_is_not_logged_at_info_without_the_option(
    hass, api_type, cloud, caplog
):
    entry = await add_entry(hass, api_type)

    with caplog.at_level(logging.INFO):
        await set_up(hass, entry)

    assert "test-token" not in caplog.text


async def test_session_token_is_not_logged_at_debug_without_the_option(
    hass, api_type, cloud, caplog
):
    entry = await add_entry(hass, api_type)

    with caplog.at_level(logging.DEBUG):
        await set_up(hass, entry)

    assert "test-token" not in caplog.text


async def test_password_hash_is_not_logged_at_debug(hass, api_type, cloud, caplog):
    entry = await add_entry(hass, api_type)

    with caplog.at_level(logging.DEBUG):
        await set_up(hass, entry)

    # MD5 of test-password
    assert "dfb450efddbb5387197c84460623675b" not in caplog.text


# Hitemp accounts read from the unversioned getDataByCode
@cloud_with(RESPONSES | {DATA_V1: "get_data_by_code.idle"})
@pytest.mark.parametrize("legacy_api_type", ["1", "2"])
async def test_legacy_api_type_sets_up(hass, cloud, wire, legacy_api_type):
    """Older versions stored the API type as a number: 1 Aqua Temp, 2 Hitemp,
    both served from the URLs mocked here."""
    entry = await add_entry(hass, legacy_api_type)

    await set_up(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert wire[0][0] == LOGIN


async def test_key_from_the_legacy_key_store_is_moved(
    hass, hass_storage, api_type, cloud
):
    key = Fernet.generate_key().decode()
    hass_storage[LEGACY_KEY_STORE] = stored(LEGACY_KEY_STORE, {"key": key})
    password = Fernet(key.encode()).encrypt(b"test-password").decode()
    entry = entry_with_password(hass, api_type, password)

    await set_up(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    assert LEGACY_KEY_STORE not in hass_storage
    assert hass_storage[CONFIG_STORE]["data"]["key"] == key


async def test_key_stored_under_the_entry_is_copied(
    hass, hass_storage, api_type, cloud
):
    key = Fernet.generate_key().decode()
    password = Fernet(key.encode()).encrypt(b"test-password").decode()
    entry = entry_with_password(hass, api_type, password)
    hass_storage[CONFIG_STORE] = stored(
        CONFIG_STORE, {entry.entry_id: {"key": key, "temperature_unit": {}}}
    )

    await set_up(hass, entry)

    # Possible bug: the entry's copy is meant to be removed, but it is popped
    # from data the store then reloads, so it stays
    assert entry.state is ConfigEntryState.LOADED
    assert hass_storage[CONFIG_STORE]["data"] == {
        "key": key,
        entry.entry_id: {"key": key, "temperature_unit": {}},
    }


async def test_credentials_stored_by_older_versions_are_dropped(
    hass, hass_storage, api_type, cloud
):
    entry = await add_entry(hass, api_type)
    key = hass_storage[CONFIG_STORE]["data"]["key"]
    hass_storage[CONFIG_STORE] = stored(
        CONFIG_STORE,
        {
            "key": key,
            "config": {"temperature_unit": {}},
            entry.entry_id: {
                "username": "old@example.com",
                "password": "old-password",
                "temperature_unit": {"000000000001": "°F"},
            },
        },
    )

    await set_up(hass, entry)

    assert hass_storage[CONFIG_STORE]["data"] == {
        "key": key,
        entry.entry_id: {"temperature_unit": {"000000000001": "°F"}},
    }


@pytest.mark.parametrize(
    ("options", "interval"),
    [
        pytest.param({}, 300, id="default"),
        pytest.param({"update_interval": 60}, 60, id="option"),
    ],
)
async def test_device_is_polled_at_the_polling_interval(
    hass, api_type, cloud, wire, freezer, options, interval
):
    entry = await add_entry(hass, api_type, options=options)
    # The interval counts from the poll setup makes
    await set_up(hass, entry)
    wire.clear()

    await tick(hass, freezer, interval - 5)
    polled_early = DATA in [endpoint for endpoint, _ in wire]
    await tick(hass, freezer, 10)

    assert (polled_early, DATA in [endpoint for endpoint, _ in wire]) == (False, True)


@cloud_with(RESPONSES | {DATA: TimeoutError()})
async def test_entry_option_sets_the_request_timeout(hass, api_type, cloud, caplog):
    entry = await add_entry(hass, api_type, options={"request_timeout": 15})

    await set_up(hass, entry)

    assert f"Request to {DATA} timed out after 15 s" in caplog.text
