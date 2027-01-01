"""Wire values, mapping-profile keys and the product allow-list of the cloud API."""

from enum import StrEnum

from .modes import FanMode, Mode

HTTP_HEADER_X_TOKEN = "x-token"

# Keys of the cloud's requests and responses whose values are credentials: the
# session token in the login response, the password hash in the login request,
# each device's secret in the device lists and the access key the app knows of.
# The legacy backend names its fields in snake_case
SECRET_KEYS = frozenset(
    {
        HTTP_HEADER_X_TOKEN,
        "password",
        "deviceSecret",
        "device_secret",
        "accessKey",
        "access_key",
    }
)

# Every heat pump the Aqua Temp Android app lists as of version 2.1.5, plus Hitemp,
# which the app doesn't list
PRODUCT_IDS = [
    "1245226668902080512",  # Hitemp
    "1132174963097280512",  # Aqua Temp
    "1656269521923575808",  # Aqua Temp
    "1663080854333558784",  # Aqua Temp
    "1596427678569979904",  # Aqua Temp
    "1674238226096406528",  # Aqua Temp
    "1650063968998252544",  # Aqua Temp
    "1668781858447085568",  # Aqua Temp
    "1186904563333062656",  # Aqua Temp
    "1158905952238313472",  # Aqua Temp
    "1442284873216843776",  # Aqua Temp
    "1732565142225256450",  # Aqua Temp
    "1548963836789501952",  # Aqua Temp
    "1669159229372477440",  # Aqua Temp
    "1650758828508766208",  # Aqua Temp
    "1845987289788989441",  # Aqua Temp
    "1245644363707658240",  # Aqua Temp
    "1411880504755519488",  # Aqua Temp
    "1580015159123103744",  # Aqua Temp
    "1723968101434449921",  # Aqua Temp
    "1747074936915042306",  # Aqua Temp
    "1747077846280486914",  # Aqua Temp
    "1752888899863797762",  # Aqua Temp
    "1777261505886740482",  # Aqua Temp
    "1811606097627443201",  # Aqua Temp
    "1821729460190392321",  # Aqua Temp
    "1833329364592959490",  # Aqua Temp
    "1855893688663838722",  # Aqua Temp
    "1905164506956177410",  # Aqua Temp
    "2034832864020103169",  # Aqua Temp
    "2039970527406370818",  # Aqua Temp
]

POWER_MODE_OFF = "0"
POWER_MODE_ON = "1"

# getDeviceStatus's status for a device the cloud can't reach
DEVICE_STATUS_OFFLINE = "OFFLINE"

HEADERS = {"Content-Type": "application/json; charset=utf-8"}

API_MAX_ATTEMPTS = 3

# Seconds a single request to the cloud may take in total, by default. The
# official app's HTTP client uses 30 s, but a control to an online device is
# answered in about 5 s and a read in under 2 s, so a longer wait only delays
# the error
API_REQUEST_TIMEOUT = 10

CONFIG_SET_MODE = "mode"
CONFIG_SET_POWER = "power"
CONFIG_SET_TEMPERATURE = "temperature"
CONFIG_SET_FAN = "fan"
CONFIG_SET_CURRENT_TEMPERATURE = "current_temperature"
CONFIG_INLET_WATER_TEMPERATURE = "inlet_water_temperature"
CONFIG_OUTLET_WATER_TEMPERATURE = "outlet_water_temperature"
# Optional: a code reading whether the compressor runs, through its catalog
# entry's on_value and off_value
CONFIG_COMPRESSOR = "compressor"
# Optional: the compressor's output frequency, and the highest frequency it is
# set to reach while heating and while cooling, each a catalog entry
CONFIG_COMPRESSOR_FREQUENCY = "compressor_frequency"
CONFIG_HEATING_MAX_FREQUENCY = "heating_max_frequency"
CONFIG_COOLING_MAX_FREQUENCY = "cooling_max_frequency"
# Optional: the compressor's type, a catalog entry. Reading 0, the device gets no
# Compressor speed sensor
CONFIG_COMPRESSOR_TYPE = "compressor_type"

PRODUCT_ID_DEFAULT = "default"

CONFIG_HVAC_MODES = "hvac_modes"
CONFIG_HVAC_OFF = str(Mode.OFF)
CONFIG_HVAC_HEAT = str(Mode.HEAT)
CONFIG_HVAC_COOL = str(Mode.COOL)
CONFIG_HVAC_AUTO = str(Mode.AUTO)
CONFIG_HVAC_SET = "set"
CONFIG_HVAC_TARGET = "target"
CONFIG_HVAC_MINIMUM = "minimum"
CONFIG_HVAC_MAXIMUM = "maximum"

CONFIG_FAN_MODES = "fan_modes"
CONFIG_FAN_AUTO = str(FanMode.AUTO)
CONFIG_FAN_LOW = str(FanMode.LOW)

DEVICE_CONTROL_VALUE = "value"
DEVICE_CONTROL_PARAM = "param"


class ProductParameter(StrEnum):
    MAPPING = "mapping"
    ENTITY_DESCRIPTION = "entity_description"
