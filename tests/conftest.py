"""pytest only honors pytest_plugins in the root conftest, so the cloud mock is
registered here for both the cloud and the integration tests. It only honors
pytest_addoption in a conftest it loads at startup, as this one always is."""

pytest_plugins = ["tests.cloud.mock_cloud"]


def pytest_addoption(parser):
    parser.addoption(
        "--write-legacy-reference",
        action="store_true",
        help="rewrite the reference test_legacy_behavior.py compares against",
    )
