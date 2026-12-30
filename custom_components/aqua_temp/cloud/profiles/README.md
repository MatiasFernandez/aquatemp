# Device profiles

These are the profiles of every API type but the legacy one (`aqua_temp_old`), whose accounts read [a frozen copy of their own](../legacy/profiles/README.md) that changes here don't reach.

What the integration polls and controls on a heat pump comes from JSON files in this folder. Each product gets a mapping (`mapping.<level>.json`: the code behind each role, such as mode, power and each mode's target temperature) and a catalog (`entity_description.<level>.json`: the parameters to poll, and the entity each one with a platform becomes). Both resolve through three levels, each one optional except the last:

1. the product, `<product id>`
2. its class, from [classes.json](classes.json). `pool_heat_pump` holds the 30 product ids the official app handles as one group, requesting the same 45 codes and 10 bit codes for all of them; they are inferred to be heat pumps from those codes, and pool ones from the app showing them with its swimming pool page and image. `pool_heat_pump` ships a catalog, a delta adding the bits the official app reads for the class to the codes `default` polls, not the app's 45, and a mapping, a delta naming the compressor bit.
3. `default`, which must have both files, complete

A file is either complete, replacing everything below it, or a delta holding only its differences from the level below. A delta names the level it applies on in `inherits`: the nearest level below it with a file of its kind. For a product in a class without that file, that's `default`; once the class gets one, the product's delta fails to load until it names the class, so whoever adds the class file checks that each delta on it still holds. Prefer a delta for a product that differs from its class or `default` in a few entries, so fixes to the level below still reach it.

- A catalog is complete as an array of entries. As an object it's a delta: `remove` lists the keys of inherited entries to drop, and each of `entries` replaces the inherited entry with the same `key` whole, keeping its place, or is appended after the inherited ones.
- A mapping is complete as an object without `inherits`. With it, it's a delta, merged into the one below key by key, nested objects included. `null` removes the key at any depth: in `hvac_modes` or `fan_modes` it drops a mode, and for an optional role such as `current_temperature` it means the product has no code for it. The resolved mapping must still give a code for `power`, `mode`, `temperature` and `fan`, which the client uses on every device, and list at least one HVAC mode and one fan mode. Mode names must be known ones, each HVAC mode but `off` needs a `set` string (`off` has none), and no two modes of a table share a wire value.
- The optional `compressor` role names the code telling whether the compressor runs, which the climate entity reports as what the heat pump is doing. It must name an entry of the product's resolved catalog with a non-empty string `on_value` (running) and a non-empty string `off_value` (stopped) that differs from it ignoring case, as readings are compared; any other value reads as unknown.
- The optional `compressor_frequency`, `heating_max_frequency` and `cooling_max_frequency` roles name the compressor's output frequency and the highest frequency it is set to reach while heating and while cooling. With the frequency and at least one maximum, the device gets a Compressor speed sensor, provided it reads at least one maximum as a number at setup; the frequency isn't checked as a number, but the sensor is dropped when the device answers its code as one it doesn't know. The catalog must poll each code: a role naming one it doesn't list is never requested, so a missing frequency leaves the sensor always unknown and a missing maximum leaves the speed unknown in its mode. A maximum that isn't a number or reads 0 also leaves the speed unknown in its mode while the compressor runs; a frequency of 0 is always 0%. The optional `compressor_type` role names the compressor type code: when it reads 0 at setup (`0.0` too) the device gets no Compressor speed sensor, as in the official app; a missing, empty or unreadable value doesn't count as 0. In auto mode the maximum is the heating or the cooling one by the same rule as the climate entity's action, from the auto mode's target and the `inlet_water_temperature` role; without them the sensor is unknown while running in auto.

```json
{
  "inherits": "default",
  "remove": ["T01"],
  "entries": [
    { "key": "T1", "name": "Suction Temp. [T1]", "platform": "sensor" }
  ]
}
```

```json
{ "inherits": "default", "hvac_modes": { "heat": { "target": "R04" } } }
```

A file breaking these rules, such as a delta naming the wrong level, removing a key the level below doesn't have or listing a key twice, fails when the integration loads, and so in the tests.

A catalog entry with `"request_field": "bitCodes"` is requested in the read's bit codes array rather than with the other codes: single bits such as `Sys1CompState` answer only there. Only an API type whose `api.<type>.json` names a `bit_codes` field has that array; on the others such an entry is neither requested nor set up as an entity.

Besides `key`, `name`, `platform` and `device_class`, an entry describes its entity with:

- `unit_of_measurement` and `state_class`, for a sensor.
- `on_value` and `off_value`, for a binary sensor: the value that reads as on, and the one that reads as off. With `off_value` set, any other value, a missing one included, makes the entity unavailable.
- `entity_category`: absent puts the entity under diagnostics, `null` with the device's main entities.
- `enabled_default`: `false` adds the entity disabled.
- `verified`: `false` when nothing confirms what the entity shows, such as a bit whose meaning and polarity were guessed rather than seen on a device or in the official app. It doesn't change the entity; it tells whoever reads the profile.

A catalog entity's English name is in [translations/en.json](../../translations/en.json) under `<level>_<key>` (lowercased, without `/`), where `<level>` is the file that defines the entry: an inherited entry uses the lower level's translation, and an entry a delta adds or replaces needs one under the delta's level.

Each API type's `api.<type>.json` names the folder its device profiles are read from in `device_profiles`, relative to `cloud/`. Its `translated_catalog_names` says whether their catalog entities are named by those translations; when `false`, an entity shows its entry's `name`. `supported` says whether the API type gets fixes and features; when `false`, setting up an entry that uses it logs a warning.

Check what a product resolves to with [utils/show-profile.py](#show-a-products-profile). A change to a profile file shows up in the [resolved-profile references](#resolved-profile-references): regenerate them and check that only the products you meant to change moved. For a live device, the diagnostics name the class and the files its profile comes from; run the script on the product id in its device data, on the version that reported it, for the rest. The script doesn't cover legacy accounts, whose files are already complete.

[docs/entities/](../../../../docs/entities/README.md) explains each entity to users, with how sure we are of it. A change that adds an entity, renames one or changes what it shows updates its entry there; the guidelines for those pages are in [docs/entities/AGENTS.md](../../../../docs/entities/AGENTS.md).

## Show a product's profile

[utils/show-profile.py](../../../../utils/show-profile.py) prints the mapping and catalog a product resolves to, its class, and the files each comes from (its chain, lowest level first). Run it from the repository root.

```bash
PYTHONPATH=. uv run python utils/show-profile.py 1442284873216843776   # one product
PYTHONPATH=. uv run python utils/show-profile.py --all                 # every known product
```

`--write-references` rewrites the [resolved-profile references](#resolved-profile-references) instead.

## Resolved-profile references

Two committed files pin what every known product's profile resolves to, plus the default, a device reporting no product and an unknown product: [tests/cloud/resolved_profiles.json](../../../../tests/cloud/resolved_profiles.json) (the mapping and catalog) and [tests/integration/resolved_entity_names.json](../../../../tests/integration/resolved_entity_names.json) (each entity's platform, key and English name). Products with the same result share one entry. The tests rebuild both and compare.

A diff in either one is a change users will see: different codes polled or controlled, entities added, removed or renamed. When a change to a profile is meant to do that, regenerate them and review the diff as part of the change; never regenerate them only to make a test pass.

```bash
PYTHONPATH=. uv run python utils/show-profile.py --write-references
```
