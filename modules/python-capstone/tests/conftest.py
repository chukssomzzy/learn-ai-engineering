"""Remove every image the Task 6 checks built, once the whole check run is over."""

import pytest
from _studytrack_docker import cleanup


@pytest.fixture(scope="session", autouse=True)
def _remove_built_images():
    try:
        yield
    finally:
        cleanup()
