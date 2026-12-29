# Aquatemp Home Assistant Integration

Home Assistant custom integration (domain `aqua_temp`, installed via HACS) for PHNIX Aqua Temp / HiTemp heat pumps, polling the vendor's cloud API.

Development setup, quality checks and release conventions are in [CONTRIBUTING.md](CONTRIBUTING.md); follow it. [ARCHITECTURE.md](ARCHITECTURE.md) explains how the code is organised and why.

## Commands

There is no build step.

```bash
uv sync                                            # set up or refresh .venv from uv.lock
uv run pre-commit run --all-files                  # full lint/format pass
uv run pre-commit run ruff-check --files <path>    # single hook on specific files
uv run pytest                                      # offline test suite, latest Home Assistant
uv run --project tests/floor --locked pytest       # oldest supported Home Assistant, from tests/floor/uv.lock
```

## Layout

Read the Principles in [ARCHITECTURE.md](ARCHITECTURE.md) before changing how a device is read or controlled.

- Add any new top-level integration module to [cloud/ruff.toml](custom_components/aqua_temp/cloud/ruff.toml) and to [tests/cloud/ruff.toml](tests/cloud/ruff.toml); they list the integration's modules one by one (see [The cloud library](ARCHITECTURE.md#the-cloud-library)). Use relative imports inside `cloud/`.
- Check a change to a device profile against the resolved-profile references with `utils/show-profile.py`; both are described in the [profiles README](custom_components/aqua_temp/cloud/profiles/README.md).
- Leave [cloud/legacy/profiles/](custom_components/aqua_temp/cloud/legacy/profiles/README.md) alone unless the change is meant to reach legacy accounts; its README says when it may be edited.
- Update `docs/entities/` in the same change that adds, renames or changes an entity, and read its [AGENTS.md](docs/entities/AGENTS.md) before editing it.
- Update `docs/api/` in the same change when what the client sends or how it reads a response changes: the matching request and its **From the integration** notes. Start from its [README](docs/api/README.md).
- Never edit a recorded fixture in [tests/cloud/fixtures/](tests/cloud/fixtures/README.md) to make a change pass: a test failing on one means the code or the test is wrong, or the API changed and needs recording again, which only the maintainer can do. For a response shape nobody has recorded, add a synthetic fixture.
- Read [tests/AGENTS.md](tests/AGENTS.md) before writing tests if your tool hasn't loaded it.

## Documentation

- One home per topic: link to a fact instead of repeating it.
- A doc changes in the same diff as the code it describes.
- A new top-level doc gets a link from the "Where to look" list in [CONTRIBUTING.md](CONTRIBUTING.md#where-to-look); a new page under `docs/` gets a line in [docs/README.md](docs/README.md).

## Pull requests

Open one only when the person you work with asks. Fill in [.github/pull_request_template.md](.github/pull_request_template.md) and keep it short:

- **Manual testing** is what someone actually checked by hand: in Home Assistant, the app, or against the cloud. Don't describe the automated tests or restate the diff. If nobody ran the change in Home Assistant, say so; never fill in "Tested on" with a setup that wasn't used. When a change touches how a heat pump is read or controlled, point the person you work with to [docs/testing-in-home-assistant.md](docs/testing-in-home-assistant.md#test-your-own-change) so they can try it on their own heat pump first.
- **Notes for reviewers** holds what the diff doesn't show: decisions and why, context from the app or the device. Describe what the change does; don't list what was left as it was or options that came up while working on it. Mention a ruled-out alternative only when a reviewer would likely suggest it. Leave it out if there is none.
- **AI use** says what the AI did and what the person did, in a sentence or two. Attribution trailers or a "Generated with" footer don't count as that.
