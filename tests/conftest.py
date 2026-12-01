import pytest

from mcpgw.paths import gateway_config


@pytest.fixture(scope="session")
def cfg():
    return gateway_config()
