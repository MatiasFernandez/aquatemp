# Tests

How the tests are organised, the fixtures and the style rules to follow: [README.md](README.md). Running the suite: [CONTRIBUTING.md](../CONTRIBUTING.md#tests).

Rules for agents:

- The resolved-profile references are expected values like fixtures: regenerate them only for a change meant to alter them (see the [profiles README](../custom_components/aqua_temp/cloud/profiles/README.md#resolved-profile-references)), never to make a test pass.
- The [legacy behavior reference](README.md#legacy-behavior-reference) may be regenerated only when the change is meant to reach legacy accounts (`aqua_temp_old`) too, and the pull request must say so. Work on drivers or on the shared device profiles never qualifies: if it makes that test fail, keep the legacy logic as it was. Edit the [legacy device profiles](../custom_components/aqua_temp/cloud/legacy/profiles/README.md#when-to-edit-them) under the same condition: only for a change meant to reach legacy accounts, which the pull request must say.
- Pinning behavior that looks wrong: keep the assertion and add `# Possible bug: ...`.
