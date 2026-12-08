"""Remove every image the checks built, once the whole check run is over."""

import pytest
from _checks import cleanup


@pytest.fixture(scope="session", autouse=True)
def _remove_built_images():
    try:
        yield
    finally:
        cleanup()
