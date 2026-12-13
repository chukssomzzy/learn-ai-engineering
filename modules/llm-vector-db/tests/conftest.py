"""Remove the database the checks started (containers, network and volume), once the whole
check run is over, even if a check failed."""

import pytest
from _checks import close


@pytest.fixture(scope="session", autouse=True)
def _remove_the_checks_database():
    try:
        yield
    finally:
        close()
