"""Config entries for the integration tests on a real Home Assistant."""

import pytest

from custom_components.aqua_temp.common.consts import CONF_API_TYPE, DOMAIN
from custom_components.aqua_temp.config_flow import DomainFlowHandler
from custom_components.aqua_temp.managers.password_manager import PasswordManager
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from tests.harness import (
    MockConfigEntry,
    enable_custom_integrations_if_needed,  # noqa: F401  autouse, see harness.py
)

from .deprecation_reports import (  # noqa: F401  autouse fixture and hooks
    home_assistant_deprecation_reports,
    pytest_deselected,
    pytest_runtest_makereport,
    pytest_sessionfinish,
    pytest_terminal_summary,
)


async def add_entry(
    hass: HomeAssistant,
    api_type: str | None,
    options: dict | None = None,
    version: int = DomainFlowHandler.VERSION,
    minor_version: int = DomainFlowHandler.MINOR_VERSION,
) -> MockConfigEntry:
    """A config entry, not set up, its password encrypted as the config flow
    stores it. In the current format unless told otherwise; an api_type of None
    leaves it out of the data."""
    data = {
        CONF_USERNAME: "test@example.com",
        CONF_PASSWORD: "test-password",
    }

    if api_type is not None:
        data[CONF_API_TYPE] = api_type

    await PasswordManager.encrypt(hass, data)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Aqua Temp",
        data=data,
        options=options or {},
        version=version,
        minor_version=minor_version,
    )
    entry.add_to_hass(hass)

    return entry


@pytest.fixture
async def config_entry(hass: HomeAssistant, api_type, cloud) -> MockConfigEntry:
    """A config entry added but not set up."""
    return await add_entry(hass, api_type)


@pytest.fixture
async def entry(hass: HomeAssistant, config_entry) -> MockConfigEntry:
    """The config entry set up and polled once."""
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    return config_entry
