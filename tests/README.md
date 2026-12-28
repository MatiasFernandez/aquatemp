# Tests

How the tests are organised and written. The commands to run them are in [CONTRIBUTING.md](../CONTRIBUTING.md#tests).

## Layout

[pytest](https://docs.pytest.org/) runs offline against a mocked cloud ([aioresponses](https://github.com/pnuckowski/aioresponses)), driving the cloud library's real API client and profiles through a full update cycle. Any request without a registered response fails the test, so nothing reaches the real cloud.

The tests follow the cloud library boundary:

- [tests/cloud/](cloud/) tests the cloud library alone. Like the library, it must not import Home Assistant or the integration; its [ruff.toml](cloud/ruff.toml) bans Home Assistant and the integration's modules one by one, but not the integration package itself. Home Assistant still has to be installed: importing `custom_components.aqua_temp.cloud` runs the integration's `__init__.py` first. The mocked cloud lives there too, in [mock_cloud.py](cloud/mock_cloud.py), which the root [conftest.py](conftest.py) registers as a pytest plugin, so the integration tests get the same fixtures.
- [tests/integration/](integration/) tests the integration side. [test_integration.py](integration/test_integration.py) sets up a config entry on a real Home Assistant from [pytest-homeassistant](https://github.com/home-assistant/core/tree/dev/packages/pytest-home-assistant) (its `hass` fixture; the floor uses its predecessor, see [tests/harness.py](harness.py)), against the mocked cloud: entities, the device registry, climate services and diagnostics.

## Deprecation check

An integration test fails if Home Assistant reports deprecated usage by `aqua_temp` while it runs, and the failure lists what to fix. Home Assistant only logs this for custom integrations, so the check turns it into a failure before a release removes the deprecated API. It typically shows up on a Dependabot bump of `pytest-homeassistant`. Fix it in that PR, or, if the fix needs more work, accept it in `ACCEPTED_DEPRECATIONS` in [tests/integration/deprecation_reports.py](integration/deprecation_reports.py) with the reason, and track the fix: its reports then show as warnings. A full run of the integration tests fails on entries that no longer match any report.

## CI and coverage

CI runs the suite on the latest and on the oldest supported Home Assistant, and both runs must pass. Both upload coverage and test results to [Codecov](https://codecov.io/gh/MatiasFernandez/aquatemp), flagged `latest` and `floor`. It merges the two, so code only one of them runs (a fallback for older Home Assistant releases) still counts as covered, and comments on pull requests with the coverage of the changed lines and any failing tests.

## Fixtures

Fixtures live in [tests/cloud/fixtures/](cloud/fixtures/), one folder per API type, and are catalogued in its [README](cloud/fixtures/README.md). List new fixtures there; a test fails otherwise.

## Resolved-profile references

The committed files pinning what every product's profile resolves to, and when to regenerate them, are described in the [profiles README](../custom_components/aqua_temp/cloud/profiles/README.md#resolved-profile-references).

## Legacy behavior reference

[test_legacy_behavior.py](integration/test_legacy_behavior.py) compares what a legacy (`aqua_temp_old`) config entry does with a committed reference, [legacy_behavior.json](integration/legacy_behavior.json), so that work on the other API types and on profiles can't change it by accident. The test's docstring says what is compared.

[AGENTS.md](AGENTS.md) says when the reference may be regenerated, and the [profiles README](../custom_components/aqua_temp/cloud/profiles/README.md#legacy-behavior-reference) has the command.

## Mutation testing

[mutmut](https://mutmut.readthedocs.io/) checks that the tests catch changes to the code: it applies small edits (mutants) to the modules in `source_paths` under `[tool.mutmut]` in [pyproject.toml](../pyproject.toml), and runs the tests covering each one. Run it on demand, not in CI, when adding or reviewing tests.

```bash
uv run mutmut run                  # every mutant, results kept in mutants/ for the next commands
uv run mutmut results              # mutants that no test caught
uv run mutmut show <mutant>        # the diff of one
uv run mutmut browse               # the same, interactively
```

A surviving mutant is a change the tests don't notice. Some are harmless edits that don't change behaviour; the rest point at a missing assertion or test. Delete `mutants/` to start over after changing the configuration.

`_LOGGER` calls are not mutated, including calls split over several lines: `do_not_mutate_patterns` under `[tool.mutmut]` skips them. Their mutants only change the log output, which few tests read, so most survive and bury the useful ones. To skip other code, prefer adding a pattern there over a `# pragma: no mutate` on each line.

## Writing tests

### Names and structure

- Name the behavior in plain language, not the code's fields or parameters.
  - ✗ `test_set_hvac_mode_with_off_param`
  - ✓ `test_hvac_off_powers_off`
- Name what is always true, not this one example's values.
  - ✗ `test_climate_is_heat_when_mode_is_1`
  - ✓ `test_climate_reports_the_device_mode`
- The module docstring says what the file covers. Test docstrings only when the name isn't enough.
- Setup, exercise and assert, separated by blank lines. No section-label comments; comments explaining why a value is expected are fine.
- One behavior per test. Compare whole values (a payload, a list of endpoints) in one assert rather than field by field.

### pytest

- Plain `assert` and test functions; no `unittest.TestCase` or test classes.
- Setup goes in fixtures. Keep a fixture in its module until another module needs it. Avoid `autouse`.
- Change the scenario by overriding `cloud_responses` per module, or with `@cloud_with(...)` per test.
- `@pytest.mark.parametrize` for the same behavior over several inputs, with readable ids.
- `pytest.raises(..., match=...)` around the failing call only.
- No `@pytest.mark.asyncio`: `asyncio_mode` is `auto`.
- No `sleep`: patch it or move the clock.

### Mocking

- Mock only the boundary: the cloud's HTTP API (already done by the harness), the clock, randomness. Never patch the integration's or library's own modules; test one level up instead.
- `patch` where the name is looked up (`...cloud.client.sleep`), not where it's defined.
- No bare `MagicMock`: use `autospec=True` or `wraps=`.
- Assert on outcomes and on what crossed the boundary (`wire`, entity states), not on `assert_called_with` against internals.

### Expected values

- Literals, or read from the profile files or fixtures. Never computed by the code under test.

### Home Assistant

- Go through the public surface: `MockConfigEntry`, `hass.services.async_call(..., blocking=True)`, then `hass.states`, the registries or diagnostics. Don't call entity methods or read coordinator attributes.
- Use the harness's `async_fire_time_changed` and the `freezer` fixture instead of rebuilding them. Import `async_fire_time_changed` and `MockConfigEntry` through [harness.py](harness.py), not from the harness package: the latest and floor environments install different ones.

### What to test

- Don't restate the implementation or check that a mock returns what it was given.
- Don't test Home Assistant or library behavior the integration doesn't add to.
- A bug fix needs a test that fails without the fix.
- Don't add tests asserting that removed code stays removed. Deleting code only needs the tests that covered it updated or removed.
