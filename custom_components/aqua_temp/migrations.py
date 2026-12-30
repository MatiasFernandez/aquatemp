"""Bring config entries stored by older versions up to the current format.

Each step stays for good: users can update from any old version, including the
original project's 3.0.37, and nothing tells us when the last one has. Don't
change a released step; add a new one with the next minor version.

Everything else can assume an entry is in the current format. Don't handle old
formats anywhere else.
"""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .cloud.api_types import APIType
from .common.consts import CONF_API_TYPE

_LOGGER = logging.getLogger(__name__)

NUMERIC_API_TYPES = {
    "1": APIType.AquaTemp,
    "2": APIType.HiTemp,
    "99": APIType.AquaTempOld,
}


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate an entry whose version isn't the config flow's current one.

    That includes entries a newer version stored: they keep their version, and
    load only if the major one is ours.
    """
    # The oldest supported Home Assistant needs a boolean, and leaves refusing a
    # newer major version to us
    if entry.version > 1:
        return False

    if entry.minor_version < 2:
        _store_api_type(hass, entry)

    return True


def _store_api_type(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """1.2: every entry has a current API type in its data.

    Saving Configure in 3.0.37 moved the type from the data to the options,
    where setup never read it. It was saved only after logging in with it, so it
    is the type the account needs. Entries with no type anywhere get the current
    Aqua Temp one. The oldest versions stored a number.
    """
    data = dict(entry.data)
    options = dict(entry.options)

    misplaced = options.pop(CONF_API_TYPE, None)
    api_type = data.get(CONF_API_TYPE, misplaced or str(APIType.AquaTemp))
    api_type = str(NUMERIC_API_TYPES.get(api_type, api_type))

    if misplaced and CONF_API_TYPE not in data:
        _LOGGER.warning(
            f"Restored the API type of {entry.title} to {api_type}, "
            "which an older version had stored where it wasn't used"
        )

    data[CONF_API_TYPE] = api_type

    hass.config_entries.async_update_entry(
        entry, data=data, options=options, minor_version=2
    )
