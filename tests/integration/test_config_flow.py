"""Config flow on a real Home Assistant: the form, the entry it creates, the
credential check's session, which is released, and the reauth and reconfigure
forms with the credentials they store."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.aqua_temp.common.consts import CONF_API_TYPE, DOMAIN
from custom_components.aqua_temp.managers.password_manager import PasswordManager
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from tests.cloud.mock_cloud import DATA, DATA_IDLE, cloud_with
from tests.harness import MockConfigEntry

from .conftest import add_entry

LOGIN = "app/user/login"
USER_INFO = "app/user/getUserInfo"

FLOW_MANAGER = "custom_components.aqua_temp.managers.flow_manager"

# Served three times: a poll logs in up to three times before it gives up
REJECTED_AT_SETUP = ["synthetic/login_rejected"] * 3


@pytest.fixture
def cloud_responses() -> dict:
    return {DATA: DATA_IDLE}


@pytest.fixture
def flow_sessions():
    """Spy on the sessions the flow creates through HA's factory.

    Yields (calls, sessions): the keyword arguments of each call, and the
    sessions returned, which are real and share HA's connector.
    """
    calls = []
    sessions = []

    def create(*args, **kwargs):
        calls.append(kwargs)
        session = async_create_clientsession(*args, **kwargs)
        session.detach = MagicMock(wraps=session.detach)
        sessions.append(session)

        return session

    with patch(f"{FLOW_MANAGER}.async_create_clientsession", create):
        yield calls, sessions


async def submit(hass, api_type: str) -> dict:
    """Open the user step and submit the credentials; returns the flow result."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    return await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_USERNAME: "test@example.com",
            CONF_PASSWORD: "test-password",
            CONF_API_TYPE: api_type,
        },
    )


def assert_released(calls: list[dict], sessions: list) -> None:
    # Not tied to HA shutdown, and detached rather than closed, which would act
    # on the shared connector
    assert len(calls) == 1
    assert calls[0].get("auto_cleanup", True) is False
    sessions[0].detach.assert_called_once_with()
    assert sessions[0].closed


def defaults(result) -> dict:
    """Each field's default, None for a field without one."""
    return {
        str(key): key.default() if callable(key.default) else None
        for key in result["data_schema"].schema
    }


async def test_valid_credentials_release_the_session(
    hass, api_type, cloud, flow_sessions
):
    result = await submit(hass, api_type)
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert_released(*flow_sessions)


@cloud_with({LOGIN: "synthetic/login_rejected"})
async def test_rejected_credentials_release_the_session(
    hass, api_type, cloud, flow_sessions
):
    result = await submit(hass, api_type)

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_credentials"}
    assert_released(*flow_sessions)


async def test_form_starts_with_the_default_title(hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert {str(key): key.default() for key in result["data_schema"].schema} == {
        "title": "Aqua Temp",
        "username": None,
        "password": None,
        "api_type": None,
    }


async def test_valid_credentials_create_an_entry_with_the_password_encrypted(
    hass, api_type, cloud
):
    result = await submit(hass, api_type)
    await hass.async_block_till_done()

    data = dict(result["data"])
    await PasswordManager.decrypt(hass, data)

    assert result["title"] == "Aqua Temp"
    assert result["data"][CONF_PASSWORD] != "test-password"
    assert data == {
        CONF_USERNAME: "test@example.com",
        CONF_PASSWORD: "test-password",
        CONF_API_TYPE: api_type,
    }


async def reauth(hass, entry, password: str | None = None) -> dict:
    """Open the reauth step, then submit password if given; returns the result."""
    result = await entry.start_reauth_flow(hass)

    if password is None:
        return result

    return await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_PASSWORD: password}
    )


async def test_reauth_asks_only_for_the_password(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)

    result = await reauth(hass, entry)

    assert (result["step_id"], [str(key) for key in result["data_schema"].schema]) == (
        "reauth_confirm",
        [CONF_PASSWORD],
    )


async def test_reauth_stores_the_new_password_encrypted(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)

    result = await reauth(hass, entry, "new-password")
    await hass.async_block_till_done()

    data = dict(entry.data)
    await PasswordManager.decrypt(hass, data)

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] != "new-password"
    assert data == {
        CONF_USERNAME: "test@example.com",
        CONF_PASSWORD: "new-password",
        CONF_API_TYPE: api_type,
    }


@cloud_with({LOGIN: "synthetic/login_rejected"})
async def test_reauth_with_a_rejected_password_asks_again(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)
    stored_password = entry.data[CONF_PASSWORD]

    result = await reauth(hass, entry, "wrong-password")

    assert (result["type"], result["errors"]) == (
        FlowResultType.FORM,
        {"base": "invalid_credentials"},
    )
    assert entry.data[CONF_PASSWORD] == stored_password


async def set_up_failing(hass, entry) -> None:
    """Set up the entry, without waiting between the poll's login attempts."""
    with patch("custom_components.aqua_temp.cloud.client.sleep", new=AsyncMock()):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()


@cloud_with({DATA: DATA_IDLE, LOGIN: [*REJECTED_AT_SETUP, *["synthetic/login"] * 2]})
async def test_reauth_loads_an_entry_whose_setup_was_rejected(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)
    await set_up_failing(hass, entry)
    before = entry.state

    await reauth(hass, entry, "new-password")
    await hass.async_block_till_done()

    assert (before, entry.state) == (
        ConfigEntryState.SETUP_ERROR,
        ConfigEntryState.LOADED,
    )


async def test_reauth_reloads_a_loaded_entry_once(hass, api_type, cloud, wire):
    entry = await add_entry(hass, api_type)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    wire.clear()

    await reauth(hass, entry, "new-password")
    await hass.async_block_till_done()

    # One login checks the password, the other is the reloaded entry's
    assert entry.state is ConfigEntryState.LOADED
    assert [endpoint for endpoint, _ in wire].count(LOGIN) == 2


async def test_reauth_with_a_lost_encryption_key_points_to_the_fix(
    hass, api_type, cloud, wire
):
    entry = await add_entry(hass, api_type)
    data = dict(entry.data) | {CONF_PASSWORD: "not-encrypted"}
    hass.config_entries.async_update_entry(entry, data=data)

    result = await reauth(hass, entry, "new-password")

    assert (result["type"], result["errors"], wire) == (
        FlowResultType.FORM,
        {"base": "corrupted_encryption_key"},
        [],
    )


@pytest.mark.parametrize(
    "cloud_responses",
    [
        pytest.param({LOGIN: 500}, id="server error"),
        pytest.param({LOGIN: TimeoutError()}, id="timeout"),
    ],
)
async def test_reauth_asks_again_when_the_cloud_fails(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)
    stored_password = entry.data[CONF_PASSWORD]

    result = await reauth(hass, entry, "new-password")

    assert (result["type"], result["errors"]) == (
        FlowResultType.FORM,
        {"base": "cannot_connect"},
    )
    assert entry.data[CONF_PASSWORD] == stored_password


# The account's id in the user info the mocked cloud serves
ACCOUNT_ID = "test-user"


async def test_new_entry_is_identified_by_the_cloud_account(hass, api_type, cloud):
    result = await submit(hass, api_type)
    await hass.async_block_till_done()

    assert result["result"].unique_id == ACCOUNT_ID


@cloud_with({DATA: DATA_IDLE, USER_INFO: {"objectResult": {}}})
async def test_new_entry_is_created_without_an_account_id(hass, api_type, cloud):
    result = await submit(hass, api_type)
    await hass.async_block_till_done()

    assert (result["type"], result["result"].unique_id) == (
        FlowResultType.CREATE_ENTRY,
        None,
    )


async def test_account_already_set_up_is_not_added_again(hass, api_type, cloud):
    MockConfigEntry(domain=DOMAIN, unique_id=ACCOUNT_ID).add_to_hass(hass)

    result = await submit(hass, api_type)

    assert (result["type"], result["reason"]) == (
        FlowResultType.ABORT,
        "already_configured",
    )


async def reconfigure(hass, entry, user_input: dict | None = None) -> dict:
    """Open the reconfigure step, then submit user_input if given."""
    result = await entry.start_reconfigure_flow(hass)

    if user_input is None:
        return result

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input
    )
    await hass.async_block_till_done()

    return result


def new_credentials(api_type: str) -> dict:
    return {
        CONF_USERNAME: "new@example.com",
        CONF_PASSWORD: "new-password",
        CONF_API_TYPE: api_type,
    }


async def test_reconfigure_shows_the_credentials_without_the_password(
    hass, api_type, cloud
):
    entry = await add_entry(hass, api_type)

    result = await reconfigure(hass, entry)

    assert (result["step_id"], defaults(result)) == (
        "reconfigure",
        {
            CONF_USERNAME: "test@example.com",
            CONF_PASSWORD: None,
            CONF_API_TYPE: api_type,
        },
    )


async def test_reconfigure_stores_the_new_credentials_encrypted(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)

    result = await reconfigure(hass, entry, new_credentials(api_type))

    data = dict(entry.data)
    await PasswordManager.decrypt(hass, data)

    assert (result["type"], result["reason"]) == (
        FlowResultType.ABORT,
        "reconfigure_successful",
    )
    assert entry.data[CONF_PASSWORD] != "new-password"
    assert (data, entry.unique_id) == (new_credentials(api_type), ACCOUNT_ID)


@cloud_with({LOGIN: "synthetic/login_rejected"})
async def test_reconfigure_with_rejected_credentials_keeps_the_entry(
    hass, api_type, cloud
):
    entry = await add_entry(hass, api_type)
    before = dict(entry.data)

    result = await reconfigure(hass, entry, new_credentials(api_type))

    assert (result["type"], result["errors"]) == (
        FlowResultType.FORM,
        {"base": "invalid_credentials"},
    )
    assert dict(entry.data) == before


async def test_reconfigure_to_an_account_another_entry_uses_is_refused(
    hass, api_type, cloud
):
    MockConfigEntry(domain=DOMAIN, unique_id=ACCOUNT_ID).add_to_hass(hass)
    entry = await add_entry(hass, api_type)
    before = dict(entry.data)

    result = await reconfigure(hass, entry, new_credentials(api_type))

    assert (result["type"], result["reason"]) == (
        FlowResultType.ABORT,
        "already_configured",
    )
    assert dict(entry.data) == before


async def test_account_already_set_up_is_refused_without_a_login(
    hass, api_type, cloud, wire
):
    """Logging in would log the existing entry out."""
    await add_entry(hass, api_type)

    result = await submit(hass, api_type)

    assert (result["type"], result["reason"], wire) == (
        FlowResultType.ABORT,
        "already_configured",
        [],
    )


async def test_reconfigure_to_another_entry_s_login_is_refused_without_a_login(
    hass, api_type, cloud, wire
):
    MockConfigEntry(domain=DOMAIN, data=new_credentials(api_type)).add_to_hass(hass)
    entry = await add_entry(hass, api_type)

    result = await reconfigure(hass, entry, new_credentials(api_type))

    assert (result["type"], result["reason"], wire) == (
        FlowResultType.ABORT,
        "already_configured",
        [],
    )


async def test_reconfigure_keeps_the_username_with_a_new_password(
    hass, api_type, cloud
):
    entry = await add_entry(hass, api_type)

    result = await reconfigure(
        hass, entry, new_credentials(api_type) | {CONF_USERNAME: "test@example.com"}
    )

    assert result["reason"] == "reconfigure_successful"


async def test_reauth_leaves_an_account_id_another_entry_has(hass, api_type, cloud):
    MockConfigEntry(domain=DOMAIN, unique_id=ACCOUNT_ID).add_to_hass(hass)
    entry = await add_entry(hass, api_type)

    result = await reauth(hass, entry, "new-password")
    await hass.async_block_till_done()

    assert (result["reason"], entry.state, entry.unique_id) == (
        "reauth_successful",
        ConfigEntryState.LOADED,
        None,
    )


@cloud_with({DATA: DATA_IDLE, LOGIN: [*REJECTED_AT_SETUP, *["synthetic/login"] * 2]})
async def test_reconfigure_loads_an_entry_whose_setup_was_rejected(
    hass, api_type, cloud
):
    entry = await add_entry(hass, api_type)
    await set_up_failing(hass, entry)
    before = entry.state

    await reconfigure(hass, entry, new_credentials(api_type))

    assert (before, entry.state) == (
        ConfigEntryState.SETUP_ERROR,
        ConfigEntryState.LOADED,
    )


@cloud_with({LOGIN: TimeoutError()})
async def test_reconfigure_asks_again_when_the_cloud_fails(hass, api_type, cloud):
    entry = await add_entry(hass, api_type)
    before = dict(entry.data)

    result = await reconfigure(hass, entry, new_credentials(api_type))

    assert (result["type"], result["errors"]) == (
        FlowResultType.FORM,
        {"base": "cannot_connect"},
    )
    assert dict(entry.data) == before


@cloud_with({DATA: DATA_IDLE, USER_INFO: {"objectResult": {}}})
async def test_reconfigure_drops_the_previous_account_id_without_a_new_one(
    hass, api_type, cloud
):
    entry = await add_entry(hass, api_type)
    hass.config_entries.async_update_entry(entry, unique_id="previous-user")

    await reconfigure(hass, entry, new_credentials(api_type))

    assert entry.unique_id is None
