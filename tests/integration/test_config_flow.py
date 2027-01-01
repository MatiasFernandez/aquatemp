"""Config flow on a real Home Assistant: the form, the entry it creates, and the
credential check's session, which is released."""

import json
import logging
from pathlib import Path
from unittest.mock import MagicMock, patch

from aiohttp import ClientError
import pytest

from custom_components.aqua_temp.common.consts import (
    CONF_API_TYPE,
    DOMAIN,
    LEGACY_DISCUSSION_URL,
)
from custom_components.aqua_temp.managers.password_manager import PasswordManager
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from tests.cloud.mock_cloud import cloud_with

LOGIN = "app/user/login"
USER_INFO = "app/user/getUserInfo"

TRANSLATIONS = (
    Path(__file__).parents[2] / "custom_components/aqua_temp/translations/en.json"
)

FLOW_MANAGER = "custom_components.aqua_temp.managers.flow_manager"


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


@pytest.mark.parametrize(
    "cloud_responses",
    [
        pytest.param({LOGIN: TimeoutError()}, id="timeout"),
        pytest.param({LOGIN: ClientError()}, id="connection-error"),
        pytest.param({LOGIN: 503}, id="http-error"),
    ],
)
async def test_unreachable_cloud_shows_the_form_again(
    hass, api_type, cloud, flow_sessions
):
    result = await submit(hass, api_type)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "cannot_connect"}
    assert hass.config_entries.async_entries(DOMAIN) == []
    assert_released(*flow_sessions)


@cloud_with({USER_INFO: 500})
async def test_cloud_error_after_login_is_logged_without_the_token(
    hass, api_type, cloud, caplog
):
    # The failed request carried the session token in its headers
    with caplog.at_level(logging.INFO):
        await submit(hass, api_type)

    [record] = [
        record
        for record in caplog.records
        if record.getMessage().startswith(
            "Cloud request failed: ClientResponseError: 500"
        )
    ]
    assert record.levelno == logging.WARNING
    assert record.exc_info is None
    assert "test-token" not in caplog.text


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


@pytest.mark.parametrize(("flow", "step"), [("config", "user"), ("options", "init")])
async def test_api_type_help_links_where_to_report_a_legacy_account(
    hass, config_entry, flow, step
):
    flows = {
        "config": lambda: hass.config_entries.flow.async_init(
            DOMAIN, context={"source": config_entries.SOURCE_USER}
        ),
        "options": lambda: hass.config_entries.options.async_init(
            config_entry.entry_id
        ),
    }
    result = await flows[flow]()

    translations = json.loads(TRANSLATIONS.read_text(encoding="utf-8"))
    description = translations[flow]["step"][step]["data_description"]["api_type"]
    assert f"({LEGACY_DISCUSSION_URL})" in description.format(
        **result["description_placeholders"]
    )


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
