# Home Assistant versions

How the integration's tests choose the Home Assistant versions they run on, and how to raise the oldest supported one.

## The latest release

The dev group's exact `pytest-homeassistant` pin (Home Assistant's own test harness, versioned like Home Assistant) decides the Home Assistant version (and `pytest` and `pytest-asyncio`): each release pins one `homeassistant` release exactly. It tracks the latest stable Home Assistant, and Dependabot bumps it. When reviewing a bump, compare the pytest settings its README suggests with `[tool.pytest.ini_options]`: `addopts` there is a temporary one the README asks for. That only works while `requires-python` is that Home Assistant's minimum Python: Dependabot resolves at the lowest Python `requires-python` allows, and doesn't see plugin releases that need a newer one. When a bump needs a newer Python, raise `requires-python` and [.python-version](../.python-version) with it.

## The floor

The oldest supported Home Assistant isn't in the lock (Dependabot couldn't bump the pin otherwise): it has a uv project of its own in [tests/floor/](../tests/floor/pyproject.toml), with its own `uv.lock` and `.python-version`. Dependabot only watches the root project, so the floor moves by hand. The floor stays on the retired `pytest-homeassistant-custom-component`, as `pytest-homeassistant` starts at 2026.11 and the two can't be installed together; [tests/harness.py](../tests/harness.py) lets the same tests run on both.

## The supported range

The oldest supported Home Assistant (the floor) and the latest one stay about 12 months apart, Home Assistant's minimum deprecation window. Testing both covers the two ends of the supported range, not the releases between them. Raise the floor when the latest moves further ahead, unless the maintainer decides to keep supporting an older one for longer; past 12 months, a deprecation can then go unnoticed between the two. To raise it:

- `homeassistant` in [hacs.json](../hacs.json), and the `homeassistant` lower bound in [pyproject.toml](../pyproject.toml) (then `uv lock`).
- [tests/floor/pyproject.toml](../tests/floor/pyproject.toml): the `pytest-homeassistant-custom-component` release pinning the new floor exactly (from 2026.11.0, `pytest-homeassistant` at the same version instead); check whether the `pycares` constraint is still needed. Then `uv lock` in `tests/floor/`.
- If the floor's minimum Python changed: ruff's `target-version` and ty's `python-version` (`[tool.ty.environment]`) in [pyproject.toml](../pyproject.toml), and `requires-python` and `.python-version` in `tests/floor/` (before `uv lock`).
- Fallbacks kept for older releases. Once the floor reaches 2026.8.0, `async_get_ha_device` in [common/device_lookup.py](../custom_components/aqua_temp/common/device_lookup.py) can drop its `async_get_device` fallback. Once it reaches 2026.11.0, the climate entity in [climate.py](../custom_components/aqua_temp/climate.py) can drop its `temperature_unit`, `current_temperature` and `target_temperature` aliases of the `native_` properties, and the floor moves to `pytest-homeassistant` too: delete [tests/harness.py](../tests/harness.py), import `MockConfigEntry` and the other helpers from `pytest_homeassistant.common`, and drop its `enable_custom_integrations_if_needed` fixture from [tests/integration/conftest.py](../tests/integration/conftest.py).
- [CHANGELOG.md](../CHANGELOG.md): users on older Home Assistant releases can no longer install it.
