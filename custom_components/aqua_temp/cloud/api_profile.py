"""Per-API-type field names and settings, from profiles/api.<type>.json."""

import asyncio
import json
from pathlib import Path
from typing import Self

from .api_types import APIParam
from .endpoints import Endpoints

CLOUD_PATH = Path(__file__).parent
PROFILES_PATH = CLOUD_PATH / "profiles"


class ApiProfile:
    """What one API type calls each field: the contents of api.<type>.json."""

    _api_type: str
    _fields: dict
    _data_endpoint: Endpoints

    def __init__(self, api_type: str, fields: dict):
        self._api_type = api_type
        self._fields = fields

        # Checked here so a path that isn't a known endpoint fails on load
        self._data_endpoint = Endpoints(fields[APIParam.DataEndpoint])

    @property
    def api_type(self) -> str:
        return self._api_type

    @property
    def data_endpoint(self) -> Endpoints:
        """Where this API type reads device data."""
        return self._data_endpoint

    @property
    def device_profiles_path(self) -> Path:
        """The folder this API type's device profiles are read from, which its
        profile names relative to this library's."""
        return CLOUD_PATH / self._fields[APIParam.DeviceProfiles]

    @property
    def translated_catalog_names(self) -> bool:
        """Whether the entities of its device profiles' catalogs are named by
        the integration's translations, rather than by the catalog itself."""
        return self._fields[APIParam.TranslatedCatalogNames]

    @property
    def supported(self) -> bool:
        """Whether this API type gets fixes and features. One that doesn't is
        kept as it is and may be removed."""
        return self._fields[APIParam.Supported]

    @classmethod
    async def load(cls, api_type: str) -> Self:
        """Read profiles/api.<api_type>.json; api_type is an APIType value."""
        file_path = PROFILES_PATH / f"api.{api_type}.json"

        # One thread hop; the file is small but the read still blocks
        content = await asyncio.to_thread(file_path.read_text, encoding="utf-8")

        return cls(api_type, json.loads(content))

    def get(self, param: APIParam):
        """This API type's value for param: a field name, the URL, or a flag
        such as keep_alive. None if the profile does not define it."""
        result = self._fields.get(str(param))

        return result
