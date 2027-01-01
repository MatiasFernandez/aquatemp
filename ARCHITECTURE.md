# Architecture

How the integration is put together and why. The commands, checks and pull request rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

## Principles

Read these before changing how a device is read or controlled.

1. Do what the official app does. Codes, request shapes and the interpretation of values follow the app the device belongs to. A deviation needs a stated reason. The app is the reference for what the cloud and the device expect.
2. Never write a code without evidence it means what we think. A read may fall back or degrade to unknown; a write doesn't, because a wrongly mapped parameter can damage the heat pump. A role with no mapping means no control, not a guessed one.
3. Prefer evidence to guesses, and say which is which. Whoever reads a profile or a page should know what was seen on a device and what was inferred.
4. Ask the cloud no more than the app does. The cloud is the vendor's service, shared by every owner of a heat pump.

## Structure

### The cloud library

[custom_components/aqua_temp/cloud/](custom_components/aqua_temp/cloud/) is the client for the cloud API: endpoints, API types, profiles and the client itself. It is a library: its modules import nothing from Home Assistant or from the rest of the integration, so it can be reasoned about without either. Its tests still need Home Assistant installed, because importing the package runs the integration's `__init__.py` first; see [tests/README.md](tests/README.md#layout). The two [ruff.toml](custom_components/aqua_temp/cloud/ruff.toml) files, this one and the one in [tests/cloud/](tests/cloud/ruff.toml), enforce that by banning Home Assistant and the integration's modules. They list those modules one by one, because the library itself lives inside the integration's package, which therefore can't be banned whole.

The tests follow the same boundary: `tests/cloud/` for the library, `tests/integration/` for the rest.

### The coordinator

Everything Home Assistant-specific lives outside `cloud/`: entities, translations, config entries and storage. The [coordinator](custom_components/aqua_temp/managers/aqua_temp_coordinator.py) translates between the library and Home Assistant, so a change in one doesn't spread into the other.

### One session per client

Each client has its own aiohttp session and its own copy of the headers, so config entries never share a token. With a shared one, each login replaced the other entry's token and the two logged each other out.

### Device profiles

What the integration polls and controls on a heat pump is data, not code: JSON files in [cloud/profiles/](custom_components/aqua_temp/cloud/profiles/README.md). Each product has a protocol mapping and a parameter catalog, which resolve through the product, its class and a default. A product that differs in a few entries holds only those, so fixes to the shared level still reach it. Supporting a new model is usually a profile and a fixture, not new code. Each API type's own profile names the folder its device profiles come from, so the code never asks which type an entry is.

### Config entry migrations

[migrations.py](custom_components/aqua_temp/migrations.py) brings config entries stored by older versions up to the current format before they are set up, so the rest of the code never handles an old one. Its steps are permanent; the module's docstring says why. A format change adds a step there and raises `MINOR_VERSION` in the [config flow](custom_components/aqua_temp/config_flow.py). The major version stays the same so that users can go back to an older release: Home Assistant doesn't load an entry whose major version is newer than the integration's.

### Legacy accounts are frozen

The `aqua_temp_old` API type is meant for accounts of old Aqua Temp app versions, but the maintainer has nothing to check it against: neither a copy of the app it is supposed to follow nor an account to test with. Why it does what it does is unknown, so the first principle can't be applied to it.

It stays for whoever still depends on it, behaving as it does now. [A test](tests/README.md#legacy-behavior-reference) pins that behavior, so the client can change for the current apps without altering it. Its device profiles are [a frozen copy](custom_components/aqua_temp/cloud/legacy/profiles/README.md), so changes to the shared profiles don't reach it. The long-term plan is to remove it, once there is proof that its users can move to the current API without trouble.

### Fixtures as evidence

The tests run offline against recorded responses of real devices, kept in [tests/cloud/fixtures/](tests/cloud/fixtures/README.md). They are what the client is checked against, which is why they are never edited to make a change pass. A response shape nobody has recorded gets a synthetic fixture, labeled as such.

### Unknown codes are learned at runtime

The cloud answers `Success` for any code it is asked for, and returns the ones a device doesn't know with an empty value and an empty `dataType`. The client records those codes per device on the first answered read, stops requesting them and creates no entity from them. A static list of the codes each product supports would need evidence for every model; the device tells us itself.
