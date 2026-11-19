# Aquatemp Home Assistant Integration

Home Assistant custom integration (domain `aqua_temp`, installed via HACS) for PHNIX Aqua Temp / HiTemp heat pumps, polling the vendor's cloud API.

Development setup, quality checks, developer scripts and release conventions are in [CONTRIBUTING.md](CONTRIBUTING.md); follow it.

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

- `custom_components/aqua_temp/cloud/` is the cloud API client: a library independent of Home Assistant and of the integration. Use relative imports inside it. [cloud/ruff.toml](custom_components/aqua_temp/cloud/ruff.toml) enforces the boundary by listing the integration's modules one by one, so add any new top-level integration module there and to [tests/cloud/ruff.toml](tests/cloud/ruff.toml).
- Everything Home Assistant-specific lives outside `cloud/`: entities, translations, config entries and storage. The coordinator translates between the library and Home Assistant.
- Device profiles in `cloud/profiles/` are JSON: field names per API type (`api.<type>.json`), and per product the protocol mapping (`mapping.<level>.json`) and parameter catalog (`entity_description.<level>.json`). Each resolves on its own through product, class (`classes.json`) and `default`; a file is complete or a delta naming the level it applies on in `inherits`. See the [profiles README](custom_components/aqua_temp/cloud/profiles/README.md), and check a change against the resolved-profile references with `utils/show-profile.py`.
- Each client has its own aiohttp session, so config entries don't share a token.
- `docs/entities/` explains each entity to users, one page per device class; read its [AGENTS.md](docs/entities/AGENTS.md) before editing it, and update an entity's entry in the same change that adds, renames or changes it.
- `docs/api/` documents the cloud API as a Bruno collection, one request per endpoint with notes; start from its [README](docs/api/README.md). When a change alters what the client sends or how it reads a response, update the matching request and its **From the integration** notes in the same change.
- Recorded fixtures in [tests/cloud/fixtures/](tests/cloud/fixtures/README.md) are real API responses and the evidence the tests check the client against. Never edit one to make a change pass: a test failing on a recorded fixture means the code or the test is wrong, or the API changed and needs recording again, which only the maintainer can do. For a response shape nobody has recorded, add a synthetic fixture.
- Tests: `tests/cloud/` for the library, `tests/integration/` for the rest. Read [tests/AGENTS.md](tests/AGENTS.md) before writing tests if your tool hasn't loaded it.

## Pull requests

Open one only when the person you work with asks. Fill in [.github/pull_request_template.md](.github/pull_request_template.md) and keep it short:

- **Manual testing** is what someone actually checked by hand: in Home Assistant, the app, or against the cloud. Don't describe the automated tests or restate the diff. If nobody ran the change in Home Assistant, say so; never fill in "Tested on" with a setup that wasn't used. When a change touches how a heat pump is read or controlled, point the person you work with to [docs/testing-in-home-assistant.md](docs/testing-in-home-assistant.md#test-your-own-change) so they can try it on their own heat pump first.
- **Notes for reviewers** holds what the diff doesn't show: decisions and why, context from the app or the device. Describe what the change does; don't list what was left as it was or options that came up while working on it. Mention a ruled-out alternative only when a reviewer would likely suggest it. Leave it out if there is none.
- **AI use** says what the AI did and what the person did, in a sentence or two. Attribution trailers or a "Generated with" footer don't count as that.
