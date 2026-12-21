# Developer scripts

The scripts import `custom_components` and `utils` as top-level packages, so run them from the repository root with `PYTHONPATH=.`.

## Call the cloud API from the CLI

[utils/api-testing.py](api-testing.py) logs in with the AquaTemp API type, fetches every device on the account, logs its data and exits.

```bash
USERNAME=you@example.com PASSWORD=secret DEBUG=true PYTHONPATH=. uv run python utils/api-testing.py
```

| Environment variable | Default | Description                       |
| -------------------- | ------- | --------------------------------- |
| `USERNAME`           | -       | Aqua Temp account username        |
| `PASSWORD`           | -       | Aqua Temp account password        |
| `DEBUG`              | `False` | `True` enables DEBUG-level output |

The API allows one login per account at a time, so running the script logs out the mobile app or Home Assistant session using the same account.

## Show a product's profile

[utils/show-profile.py](../custom_components/aqua_temp/cloud/profiles/README.md#show-a-products-profile) prints the mapping and catalog a product resolves to; its page explains how to use it.

## Generate entity descriptions from the app resources

[utils/parse-resources.py](parse-resources.py) reads the parameter names from each device's `utils/devices/<device>/resources.xml`, which is extracted from the mobile app. It maps them with that device's `consts.py`, and logs the resulting entity descriptions and translation keys.

```bash
PYTHONPATH=. uv run python utils/parse-resources.py
```

Limitations of the script as it stands:

- File paths use Windows separators (`\\`), so it only finds the XML files on Windows.
- Writing `custom_components/aqua_temp/cloud/profiles/entity_description.<device>.json` is commented out. Uncomment it to regenerate the files, or copy the logged output.

## Install a change on Home Assistant

[utils/serve.py](serve.py) serves the working tree's integration on the local network, and [utils/install.sh](install.sh) installs it, or a pull request or branch from GitHub, on Home Assistant. [Testing a change in Home Assistant](../docs/testing-in-home-assistant.md) explains how to use them.

## Call the cloud API by hand

[docs/api/](../docs/api/README.md) is a [Bruno](https://www.usebruno.com/) collection documenting what we know about the cloud API, one request per endpoint. Its notes mark what was probed against the live API and what comes from the integration's client; add what you find when you probe.
