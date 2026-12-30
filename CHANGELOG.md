# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Entries up to 3.0.37
predate this fork and keep their original format.

## [Unreleased]

### Deprecated

- The "Aqua Temp (<=1.5.8)" API type is unsupported: it stays as it is, gets no fixes or features of its own, and may be removed later. Setting up an entry that uses it logs a warning. If you use it, please [tell us](https://github.com/MatiasFernandez/aquatemp/discussions)

### Fixed

- The downloaded diagnostics hide the private data of old Aqua Temp accounts (names, emails, phone numbers and device secrets) if the cloud sends it named in that backend's style, such as `real_name` instead of `realName`. The debug log hides the device secret in the same way

### Security

- Verify the cloud's TLS certificate. Requests went out without checking it, so anyone able to intercept the connection could read the login and the session token. If the vendor lets its certificate expire, the integration can't connect until they renew it

## [3.7.0] - 2026-12-28

### Changed

- Require Home Assistant 2026.1 or newer (was 2025.11)

### Fixed

- Accounts created in the HiTemp app can log in with the HiTemp API type. Login failed with "Invalid credentials" because the integration looked up the Aqua Temp app's account for that email, which the cloud keeps separately
- Home Assistant 2026.11 no longer logs deprecation warnings about the climate entity's temperatures. Without this change, they would stop working in Home Assistant 2027.11
- Read the bundled device profiles without the `aiofiles` package, which the integration used without declaring it and so relied on Home Assistant happening to include it
- The setup and Configure forms say "Failed to connect to the cloud, please try again" when the cloud doesn't answer in time, can't be reached or answers with an error, instead of "Unknown error occurred" and a traceback in the log. The entry is left as it was
- On old Aqua Temp accounts, a heat pump the cloud reports offline keeps its entities available and can be controlled, as before 3.4.0. Nobody has checked whether that cloud reports the offline state correctly, and a wrong one would block a working heat pump. The Status sensor still shows what the cloud reports. If the heat pump really is offline, its entities show the last values the cloud got as if they were current, and a control is sent anyway instead of being refused right away

## [3.6.0] - 2026-11-16

### Added

- Binary sensors for the status bits the official app reads on Aqua Temp pool heat pumps: Compressor and Water flow, and, added disabled under diagnostics, the inlet, outlet and ambient temperature sensor faults, the external stop, the high and low pressure protections, the external mode switch and the master unit. Hitemp and old Aqua Temp accounts don't get them: their endpoints can't read these bits
- The climate entity of an Aqua Temp pool heat pump reports what it is doing (heating, cooling, idle or off) from whether the compressor runs, so the card and history no longer show it heating while the compressor is stopped. In auto mode it follows the official app's rule: heating while the auto target temperature is above the inlet water temperature, cooling otherwise. Not for Hitemp and old Aqua Temp accounts, which can't read the compressor bit
- The downloaded diagnostics show each device's profile: its product class and the profile files its mapping and parameter list come from. The log line binding a device to its profile names the same files
- The downloaded diagnostics show the account's API type
- A Compressor speed sensor: the compressor's output frequency as a percentage of the maximum it is set to reach while heating or while cooling. 0% while stopped; in auto mode it uses the heating or cooling maximum by whether the auto target temperature is above the inlet water temperature, as the official app does. Hitemp units don't get it, and neither does a unit that reads no maximum or whose compressor type reads 0, as in the official app for the latter; in a mode whose maximum is missing or 0 it is unknown while the compressor runs

### Fixed

- Removed the deprecated Home Assistant constant `CONN_CLASS_LOCAL_POLL`
- A command sent to a device before its first update, as when an earlier device's update fails after a reload, uses the codes of the device's own product instead of the default ones. A Hitemp unit, for one, was sent the default power code

## [3.5.0] - 2026-11-04

### Added

- A warning in the log when the cloud answers a device read with no values
- A warning in the log when the two codes read for the same value disagree

### Changed

- Aqua Temp accounts read device data from the cloud's versioned endpoint (`v5/getDataByCode`), the one the official app uses; Hitemp and old Aqua Temp accounts are unchanged
- Most Aqua Temp devices read the water temperatures, the heating target and the target bounds through the codes the official app uses, falling back to the previous ones on units that don't answer them. Hitemp and old Aqua Temp accounts are unchanged

### Security

- Stop logging the session token and the password hash at DEBUG level. The login response, with its token, and the login request, with the password hash, were logged whole, so a debug log attached to an issue handed out a live session whether or not **Log session token** was on. That option's warning is now the only place the token is logged
- Stop logging each device's secret at DEBUG level, the same secret the downloaded diagnostics already redact. The device lists and each discovered device were logged whole, secret included

## [3.4.2] - 2026-11-02

### Security

- Redact each device's secret in the downloaded diagnostics, where it showed in the device data from the cloud. It looks like the credential the heat pump's Wi-Fi module uses to connect to the cloud
- Redact the account's personal data in the downloaded diagnostics: the user name in the login details, and the owner's email address, user name, real name and phone numbers in the device data

## [3.4.1] - 2026-11-02

### Fixed

- A device with no nickname in the app is named `Aqua Temp <device code>` instead of having no name, which gave entity ids starting with `none_` and a climate entity without a name. Existing entity ids are kept; to fix them, use "Recreate entity IDs" on the device page

## [3.4.0] - 2026-11-01

### Added

- Support for 15 more Aqua Temp heat pump product IDs, the ones the official app lists as heat pumps and the allow-list missed. They use the default profile. Until now such a unit was only found when no other device on the account matched the allow-list, and was missing otherwise
- The setup and options forms explain that the cloud allows one login per account, that the username is the email address, that the app may have cut a password longer than 16 characters to its first 16, and which API type to pick
- Refresh Data button on each device, in its Diagnostic section, to poll the cloud on demand instead of waiting for the next scheduled update. It stays available after a failed update, so it can be used to retry
- **Polling interval** and **Request timeout** options in the integration's Configure dialog: how often the cloud is polled, from 30 to 3600 seconds (default 300, as before), and how long a request may take before it fails, from 5 to 60 seconds (default 10)

### Fixed

- The Status binary sensor always showed disconnected. It now reads the online state from the cloud: on when the unit is online, off when it is offline, and unavailable when the cloud reports neither

### Security

- Redact the account's email address in the downloaded diagnostics, where it showed in the configuration section

### Changed

- Requests to the cloud give up after 10 seconds by default, and fail with a message saying so. A control to an online heat pump is answered in about 5 seconds and a read in under 2. Before, a request that got no answer kept the service call waiting for minutes, as Home Assistant's default allows 5 minutes per attempt and a control request makes up to 3
- A control is sent again only after a connection error or a server error, up to 3 attempts in all, or once after logging in again when the session expired. A control that times out or that the cloud rejects fails right away, instead of being sent 3 times and keeping the service call waiting
- A control the heat pump doesn't acknowledge fails with an error saying it didn't respond and that the change may or may not have been applied. The cloud gives up on the heat pump after about 50 seconds, and the request after 10 by default
- After a control fails, the integration polls the cloud again, so its entities show the values the cloud reports. A heat pump that is slow to acknowledge may still apply the change later, which shows on a later poll
- While the cloud reports the heat pump offline, the entities showing its values, the thermostat included, are unavailable. The cloud keeps answering with the last values it got, which showed as current. Status, API Status and Temperature Unit stay available. The cloud takes 4 to 5 minutes to notice the heat pump went offline
- A control to a heat pump the cloud reports offline fails right away with an error saying so, instead of waiting for the cloud to give up on it
- Entities for values the heat pump doesn't report are no longer created, and those values are no longer polled. The integration tells them apart from the heat pump's first answer after setup or reload. Entities created for them before stay in the entity registry, shown as no longer provided, and can be deleted
- Entities are named after the device as named in Home Assistant, instead of its nickname in the Aqua Temp app. New entities of a device renamed in Home Assistant no longer repeat the device in their entity ID (`sensor.pool_water_dt`, not `sensor.pool_heat_pump_water_dt`), and friendly names follow later renames. Friendly names change for devices already renamed in Home Assistant. Existing entity IDs are kept; to fix doubled ones, use "Recreate entity IDs" on the device page

### Removed

- Product ID 1664085465655808000 from the allow-list: the official app treats it as a dehumidifier, which got heat pump sensors and a thermostat that reported nothing. If it is the only device on the account, it is still found through the unfiltered fallback

## [3.3.0] - 2026-10-28

### Changed

- Internal restructuring of the cloud API client; no configuration changes needed

### Fixed

- Downloading diagnostics for a single device failed with an error; it now returns that device's data and entities, as in the config entry diagnostics
- Report a rejected login as invalid credentials when the response carries no login result, instead of failing setup with a generic "Failed to initialize session" error
- Release the HTTP session the config and options flows use to check credentials once the check finishes; each form submission used to keep one session and one shutdown listener until Home Assistant stopped
- With two config entries, each logged the other out, because they shared one session token
- On Hitemp heat pumps, setting the fan mode to off or high sent no value; fan mode writes now use the device profile's values

## [3.2.0] - 2026-10-24

### Added

- "Water ΔT" sensor (outlet minus inlet water temperature) on devices whose profile maps the inlet and outlet water temperatures (the default profile does)

### Changed

- Require Home Assistant 2025.11 or newer (was 2024.1)

### Security

- Stop logging config and options flow input, which included the plaintext password; only the API type and session-token toggle are logged on submit

## [3.1.0] - 2026-10-24

_First release of the [MatiasFernandez/aquatemp](https://github.com/MatiasFernandez/aquatemp) fork, based on upstream 3.0.43_

### Added

- Allow parameter JSON files to override `entity_category` and `state_class` per sensor
- Document login failures caused by passwords longer than 16 characters (proposed upstream in [tkejzlar/aquatemp#3](https://github.com/tkejzlar/aquatemp/pull/3))
- Opt-in option to log the session token at WARNING level, for making manual API requests without logging the integration out

### Changed

- Promote inlet, outlet and ambient water temperatures to primary sensors with long-term statistics (proposed upstream in [tkejzlar/aquatemp#4](https://github.com/tkejzlar/aquatemp/pull/4))
- Point manifest documentation, issue tracker and code owner at this fork
- Saving options reloads the integration, so changes take effect without a manual reload

### Fixed

- Keep target temperature visible and editable when HVAC mode is OFF (proposed upstream in [tkejzlar/aquatemp#2](https://github.com/tkejzlar/aquatemp/pull/2))

## [3.0.43] - 2026-05-12

_Released in [tkejzlar/aquatemp](https://github.com/tkejzlar/aquatemp)_

### Added

- DEBUG-level login-failure diagnostics that log the shape of the credentials (length, encoding, whitespace), never their content

## [3.0.42] - 2026-05-12

_Released in [tkejzlar/aquatemp](https://github.com/tkejzlar/aquatemp)_

### Added

- Support for product ID 1845987289788989441 [PR #1](https://github.com/tkejzlar/aquatemp/pull/1) by [@cmoine](https://github.com/cmoine)
- Log the cloud's `error_code` / `error_msg` at WARNING level when login fails

## [3.0.41] - 2026-04-29

_Released in [tkejzlar/aquatemp](https://github.com/tkejzlar/aquatemp)_

### Changed

- Fall back to all devices on the account when none matches the `PRODUCT_IDS` allow-list

## [3.0.40] - 2026-04-26

_Released in [tkejzlar/aquatemp](https://github.com/tkejzlar/aquatemp)_

### Fixed

- "Config entry was never loaded" errors when unloading after a partial setup failure

## [3.0.39] - 2026-04-26

_Released in [tkejzlar/aquatemp](https://github.com/tkejzlar/aquatemp)_

### Fixed

- Integration staying unloaded when DNS is not ready during Home Assistant boot

## [3.0.38] - 2026-04-26

_Released in [tkejzlar/aquatemp](https://github.com/tkejzlar/aquatemp)_

### Fixed

- Login failing with valid credentials because the options flow dropped the API type, falling back to the legacy endpoint
- Network and parsing errors reported as "Invalid credentials"
- Retries sleeping 1000 seconds instead of 1 second, which hung setup and service calls
- "Already been setup" errors after a failed setup attempt
- No recovery from partial failures: now re-logs in, and marks entities unavailable when the cloud is unreachable

## 3.0.37

- Initialize data using `async_request_refresh` instead of `async_config_entry_first_refresh` to remove warning message

## 3.0.36

- Add support for more products [PR #83](https://github.com/radical-squared/aquatemp/pull/83) by [@Know1](https://github.com/Know1)

## 3.0.35

- Fix minimum / maximum values according to HVAC mode

## 3.0.34

- Fix relative path of config files

## 3.0.33

- Fix "detected blocking call to open inside the event loop by custom integration" error

## 3.0.32

- Fix warning - StrEnum is a deprecated alias which will be removed in HA Core 2025.5. Use enum.StrEnum instead

## 3.0.31

- Disable climate backwards compatibility flag

## 3.0.30

- Fix error message `implicitly supporting turn_on/turn_off` introduced in v2024.2

## 3.0.29

- Replaced soon (2025) to get deprecated SUPPORT\_\* constant with ClimateEntityFeature

## 3.0.28

_Minimum HA Version: 2024.1.0b0_

- Set minimum HA version for component to 2024.1.0b0

## 3.0.27

_Minimum HA Version: 2024.1.0_

- Adjust code to HA 2024.1.0

## v3.0.26

- Change API update from 30 seconds to 5 minutes, will update also when action is being performed
- Redact sensitive details from diagnostic file
- Fix diagnostic file creation process

## v3.0.25

### Breaking Change!

Password store format changed, up until now, password saved as the hash being send to the API,

To allow the enhanced functionality added, to edit Credentials and API Type, the password is now being saved encrypted and decrypted in 2 flows:

1. Edit integration details
2. On startup (hashed and sent to the API)

As result of that process, you need to re-setup the integration.

### Changes

- Add to set up configuration form new field of title to define the name of the integration
- Add edit integration details - Title, Credentials and API Type
- Refactor component initialization code to simplify process
- Fix `UndefinedType._singleton` name for climate entity

## v3.0.24

- Add missing configuration for API param 'error_code'

## v3.0.23

- Fix APIParam class, caused corrupted data on component creation and error code handling

## v3.0.22

- Fix binary sensor state evaluation

## v3.0.21

- Fix vacuum entity name
- Fix add integration (config) error handling

## v3.0.20

- Fix error handling when performing an action
- Optimize components loading

## v3.0.19

- Fix error handling when fetch data failed

## v3.0.18

- Add more parameters to API type configuration
- Extract model for HA DeviceInfo from API
- Add translation key to all components with name ready for translation

## v3.0.17

- Fix logic to extract protocol codes
- Fix mappings of product ID 1442284873216843776

## v3.0.16

- Optimize error handling for fetch device data

## v3.0.15

- Add log to update device

## v3.0.14

- Fix for the new capability of AquaTemp of single app to login, will re-login on every attempt to perform action / refresh
- Add new binary sensor of `API Status` represents whether the API is authenticated (logged in) or not

## v3.0.13

- Add API Type drop-down to configuration (Aqua Temp, Hitemp, Aqua Temp [<=1.5.8])
- Update authentication process

## v3.0.12

- Fix config flow, API manager constructor requires three parameters but only two are passed when creating it

## v3.0.11

- Per device's product ID parameters support

## v3.0.10

- Handling expired token error (401) more gracefully (re-login)

## v3.0.9

- Add support for product ID `1245226668902080512` [#25](https://github.com/radical-squared/aquatemp/issues/25)

## v3.0.8

- Fix missing `Off` mode for climate

## v3.0.7

- Improve support for devices of product ID `1442284873216843776`

## v3.0.6

- Fix device's empty values as `None` handling

## v3.0.5

- Set device's empty values as `None`

## v3.0.4

- Add device discovery for new devices without need to reload integration
- Fix integration reload issue
- Entities code clean up
- API stabilization after timeout
- Fix target temperature parameter mapping (Heat, Cool and Auto)
- Fix parameter mapping for P01 (Water pump mode)

## v3.0.3

- Fix setting HVAC mode
- Support shared devices
- Support multiple product IDs, Solution provided by [sjtrny](https://github.com/sjtrny) for issue [#25](https://github.com/radical-squared/aquatemp/issues/25)

## v3.0.2

- Fix configuration saving, without credentials
- Fix socket timeouts
- Add `suggested_unit_of_measurement=UnitOfElectricPotential.VOLT` to sensors of `SensorDeviceClass.VOLTAGE`
- Fix token clean-up
- Code clean up for entities
- HVAC Mode Mapping in v3.0.1 is mixed up [#29](https://github.com/radical-squared/aquatemp/issues/29)
- Block API operations if initial login failed

## v3.0.1

- Refactor entity's creation (using EntityDescription)
- Mapped all protocol codes to `EntityDescription`
- Add more entities (updated list in README)
- Create [Protocol Codes](https://github.com/radical-squared/aquatemp/blob/master/PROTOCOL_CODES.md) document
- Fix `climate` HVAC Modes

## v3.0.0

- Major refactor to the code - Breaking changes
- Configuration is available only from UI
- Supports multiple accounts (different credentials)
- Supports multiple devices (different devices on the same account)
- Add centralized `DataUpdateCoordinator` to communicate with the API and post updates to HA components
- Set minimum and maximum temperature based on the current HVAC mode relevant for the device (from API)
- Add `diagnostic` component to output data from API and configuration for troubleshooting (replacing the need for extra codes attributes)
- Add `binary_sensor` components for Power (Is on), Status (Is online) and Fault (Has fault)
- Add `select` component for choosing the Temperature Unit (C/F)
- Add `sensor` components for each of the temperature reading (T01-T03)
- Simplified `climate` component to include just its functionality without additional attributes (moved to dedicated components)
- Add mapping of more Protocol Codes (Parameters) for later support of more sensors/binary_sensors

[Unreleased]: https://github.com/MatiasFernandez/aquatemp/compare/v3.7.0...HEAD
[3.7.0]: https://github.com/MatiasFernandez/aquatemp/compare/v3.6.0...v3.7.0
[3.6.0]: https://github.com/MatiasFernandez/aquatemp/compare/v3.5.0...v3.6.0
[3.5.0]: https://github.com/MatiasFernandez/aquatemp/compare/v3.4.2...v3.5.0
[3.4.2]: https://github.com/MatiasFernandez/aquatemp/compare/v3.4.1...v3.4.2
[3.4.1]: https://github.com/MatiasFernandez/aquatemp/compare/v3.4.0...v3.4.1
[3.4.0]: https://github.com/MatiasFernandez/aquatemp/compare/v3.3.0...v3.4.0
[3.3.0]: https://github.com/MatiasFernandez/aquatemp/compare/v3.2.0...v3.3.0
[3.2.0]: https://github.com/MatiasFernandez/aquatemp/compare/v3.1.0...v3.2.0
[3.1.0]: https://github.com/MatiasFernandez/aquatemp/compare/b163b69...v3.1.0
[3.0.43]: https://github.com/tkejzlar/aquatemp/compare/07b9856...b163b69
[3.0.42]: https://github.com/tkejzlar/aquatemp/compare/7d6e14b...07b9856
[3.0.41]: https://github.com/tkejzlar/aquatemp/compare/2bfffe4...7d6e14b
[3.0.40]: https://github.com/tkejzlar/aquatemp/compare/a01fa08...2bfffe4
[3.0.39]: https://github.com/tkejzlar/aquatemp/compare/10d398a...a01fa08
[3.0.38]: https://github.com/tkejzlar/aquatemp/compare/27e4fe9...10d398a
