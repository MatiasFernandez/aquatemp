"""API profiles: where each API type reads device data, what it calls the codes,
whether it reads through the semantic codes, whether its offline status is acted
on, which device profiles it reads, whether their entities' names are translated,
and whether it is supported."""

from pathlib import Path

import pytest

from custom_components.aqua_temp.cloud.api_profile import ApiProfile
from custom_components.aqua_temp.cloud.api_types import APIParam, APIType

# Literal on purpose: the expected values must not come from the config under test
DATA_REQUESTS = {
    APIType.AquaTemp: ("app/device/v5/getDataByCode", "codes"),
    APIType.HiTemp: ("app/device/getDataByCode", "protocalCodes"),
    APIType.AquaTempOld: ("app/device/getDataByCode", "protocal_codes"),
}

SEMANTIC_CODES = {
    APIType.AquaTemp: True,
    APIType.HiTemp: False,
    APIType.AquaTempOld: False,
}

OFFLINE_STATUS = {
    APIType.AquaTemp: True,
    APIType.HiTemp: True,
    APIType.AquaTempOld: False,
}

CLOUD = Path(__file__).parents[2] / "custom_components/aqua_temp/cloud"

DEVICE_PROFILES = {
    APIType.AquaTemp: CLOUD / "profiles",
    APIType.HiTemp: CLOUD / "profiles",
    APIType.AquaTempOld: CLOUD / "legacy/profiles",
}

SUPPORTED = {
    APIType.AquaTemp: True,
    APIType.HiTemp: True,
    APIType.AquaTempOld: False,
}

TRANSLATED_CATALOG_NAMES = {
    APIType.AquaTemp: True,
    APIType.HiTemp: True,
    APIType.AquaTempOld: False,
}


@pytest.mark.parametrize(
    ("profile_type", "expected"), DATA_REQUESTS.items(), ids=list(DATA_REQUESTS)
)
async def test_data_endpoint_and_code_field(profile_type, expected):
    profile = await ApiProfile.load(profile_type)

    assert (
        profile.get(APIParam.DataEndpoint),
        profile.get(APIParam.DataCodes),
    ) == expected


def test_unknown_data_endpoint_fails_on_load():
    fields = {"data_endpoint": "app/device/v6/getDataByCode"}

    with pytest.raises(ValueError, match="v6/getDataByCode"):
        ApiProfile(APIType.AquaTemp, fields)


@pytest.mark.parametrize(
    ("profile_type", "expected"), SEMANTIC_CODES.items(), ids=list(SEMANTIC_CODES)
)
async def test_reads_through_semantic_codes(profile_type, expected):
    profile = await ApiProfile.load(profile_type)

    assert profile.get(APIParam.SemanticCodes) is expected


@pytest.mark.parametrize(
    ("profile_type", "expected"), OFFLINE_STATUS.items(), ids=list(OFFLINE_STATUS)
)
async def test_acts_on_the_offline_status(profile_type, expected):
    profile = await ApiProfile.load(profile_type)

    assert profile.get(APIParam.OfflineStatus) is expected


@pytest.mark.parametrize(
    ("profile_type", "expected"), DEVICE_PROFILES.items(), ids=list(DEVICE_PROFILES)
)
async def test_names_the_folder_of_its_device_profiles(profile_type, expected):
    profile = await ApiProfile.load(profile_type)

    assert profile.device_profiles_path == expected


@pytest.mark.parametrize(
    ("profile_type", "expected"),
    TRANSLATED_CATALOG_NAMES.items(),
    ids=list(TRANSLATED_CATALOG_NAMES),
)
async def test_says_whether_catalog_names_are_translated(profile_type, expected):
    profile = await ApiProfile.load(profile_type)

    assert profile.translated_catalog_names is expected


@pytest.mark.parametrize(
    ("profile_type", "expected"), SUPPORTED.items(), ids=list(SUPPORTED)
)
async def test_says_whether_it_is_supported(profile_type, expected):
    profile = await ApiProfile.load(profile_type)

    assert profile.supported is expected
