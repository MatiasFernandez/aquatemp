# Tests

How the tests are organised, the fixtures and the style rules to follow: [README.md](README.md). Running the suite: [CONTRIBUTING.md](../CONTRIBUTING.md#tests).

Rules for agents:

- The resolved-profile references are expected values like fixtures: regenerate them only for a change meant to alter them (see the [profiles README](../custom_components/aqua_temp/cloud/profiles/README.md#resolved-profile-references)), never to make a test pass.
- Pinning behavior that looks wrong: keep the assertion and add `# Possible bug: ...`.
